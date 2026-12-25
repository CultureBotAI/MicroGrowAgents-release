"""Launcher for the registered Claude Code cohorts, exercised only with a fake CLI.

Plan mode makes no call of any kind. A run goes through the registered gates, writes a
fresh session directory with the retained native transcript and a payload-free model
log, certifies the trace before the schema, and stops the batch on any non-VALID
record. Refusals are terminal and never retried; the cross-cohort model sequence keeps
every claude-opus-5-5 block ahead of claude-fable-5-1. Outputs go to a temporary root;
the registered prompts, schemas and evidence are read from the checkout unchanged.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest
import yaml
from jsonschema import validate

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_claude_program as launcher  # noqa: E402
from claude_fake_cli import write_fake_cli  # noqa: E402
from run_program import _trial_key, registered_canary, trial_blocker  # noqa: E402

PREREG = ROOT / "provenance/prereg"
LADDER = PREREG / "agentic_prereg_claude_units_v1.yaml"
FAULT_OPUS = PREREG / "agentic_prereg_claude_faults_opus_v1.yaml"
FAULT_FABLE = PREREG / "agentic_prereg_claude_faults_fable_v1.yaml"
COMMIT = "0" * 40


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


@pytest.fixture
def no_process(monkeypatch):
    """Fail the test if anything tries to start a process."""

    def refuse(*args, **kwargs):
        raise AssertionError("plan mode started a process: " + repr(args[:1]))

    monkeypatch.setattr(subprocess, "Popen", refuse)
    monkeypatch.setattr(subprocess, "run", refuse)


def plan_output(capsys, argv: list[str]) -> dict:
    assert launcher.main(argv) == 0
    return json.loads(capsys.readouterr().out)


def registered(profile: Path) -> dict:
    """A policy registering ``profile`` as both models' dedicated config dir (#1330)."""
    policy = copy.deepcopy(launcher.load_policy())
    policy["auth"]["config_dirs"] = {"claude-opus-5-5": str(profile),
                                     "claude-fable-5-1": str(profile)}
    return policy


def register_profile(monkeypatch, profile: Path) -> dict:
    """Make ``launcher.main`` see ``profile`` as the registered config dir of both models."""
    policy = registered(profile)
    monkeypatch.setattr(launcher, "load_policy", lambda path=None: policy)
    return policy


def test_plan_mode_makes_no_calls_and_lists_the_ladder(no_process, capsys):
    plan = plan_output(capsys, ["--config", str(LADDER)])
    assert plan["mode"] == "PLAN" and plan["planned"] == 40
    trials = plan["trials"]
    assert [t["model_group"] for t in trials] == ["primary"] * 20 + ["secondary"] * 20
    assert [t["arm"] for t in trials[:4]] == ["L1", "L2", "L3", "L0"]
    assert all(t["replicate"] == 0 for t in trials[:4] + trials[20:24])


@pytest.mark.parametrize("path", [FAULT_OPUS, FAULT_FABLE])
def test_plan_mode_lists_the_fault_only_cohort(no_process, capsys, path):
    plan = plan_output(capsys, ["--config", str(path)])
    assert plan["planned"] == 120
    assert {t["phase"] for t in plan["trials"]} == {"fault"}


def test_plan_filters_keep_the_registered_order(no_process, capsys):
    full = plan_output(capsys, ["--config", str(LADDER)])["trials"]
    some = plan_output(capsys, ["--config", str(LADDER), "--model-group", "secondary",
                                "--arm", "L2", "--limit", "2"])
    assert some["trials"] == [t for t in full if t["model_group"] == "secondary"
                              and t["arm"] == "L2"][:2]


def test_config_is_required(no_process):
    with pytest.raises(SystemExit):
        launcher.main([])


def test_only_the_registered_claude_harness_is_accepted(tmp_path, no_process):
    config = load(LADDER)
    config["execution"]["harness"] = "Codex CLI"
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError, match="Claude"):
        launcher.main(["--config", str(path)])


def test_run_mode_stops_at_the_missing_tag_before_any_session(tmp_path, monkeypatch):
    """The tag lookup runs against a repository without the tag (#1368, #1369).

    Once the cohort tags were published, a checkout that has them passed the real lookup
    and reached the binary check, so the test must not depend on the tag's absence.
    """
    from run_program import check_frozen_protocol

    def refuse(*args, **kwargs):
        raise AssertionError("a gate was bypassed")

    monkeypatch.setattr(launcher, "verify_binary", refuse)
    monkeypatch.setattr(launcher, "run_one", refuse)
    monkeypatch.setattr(launcher, "execute", refuse)
    untagged = tmp_path / "untagged"
    untagged.mkdir()
    subprocess.run(["git", "-C", str(untagged), "init", "-q"], check=True)
    seen = []

    def lookup(root, inventory, tag):
        seen.append((root, inventory, tag))
        return check_frozen_protocol(untagged, untagged / inventory.relative_to(root), tag)

    monkeypatch.setattr(launcher, "check_frozen_protocol", lookup)
    profile = tmp_path / "profile"
    profile.mkdir()
    register_profile(monkeypatch, profile)
    with pytest.raises(ValueError, match="tag is absent: agentic-prereg-claude-units-v1"):
        launcher.main(["--config", str(LADDER), "--run", "--model-group", "primary",
                       "--claude-config-dir", str(profile)])
    config = load(LADDER)
    assert seen == [(launcher.ROOT, launcher.ROOT / config["paths"]["protocol_inventory"],
                     config["execution"]["requires_tag"])]


def test_run_mode_requires_an_explicit_config_dir(no_process):
    with pytest.raises(SystemExit):
        launcher.main(["--config", str(LADDER), "--run"])


def _binary(tmp_path: Path, output: str = "2.1.292 (Claude Code)") -> Path:
    path = tmp_path / "pinned" / "claude"
    path.parent.mkdir(parents=True)
    path.write_text(f"#!/bin/sh\necho '{output}'\n")
    path.chmod(0o755)
    return path


def test_pinned_binary_requires_path_sha_and_version(tmp_path):
    binary = _binary(tmp_path)
    config = load(LADDER)
    config["execution"].update(cli_pinned_copy=str(binary),
                               cli_sha256=hashlib.sha256(binary.read_bytes()).hexdigest())
    policy = launcher.load_policy()
    policy["binary"]["sha256"] = config["execution"]["cli_sha256"]
    assert launcher.verify_binary(config, policy) == binary
    bad = copy.deepcopy(config)
    bad["execution"]["cli_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="sha256"):
        launcher.verify_binary(bad, policy)
    other = _binary(tmp_path / "o", "2.1.300 (Claude Code)")
    config["execution"].update(cli_pinned_copy=str(other),
                               cli_sha256=hashlib.sha256(other.read_bytes()).hexdigest())
    policy["binary"]["sha256"] = config["execution"]["cli_sha256"]
    with pytest.raises(ValueError, match="version"):
        launcher.verify_binary(config, policy)


def test_registered_config_pins_the_policy_binary():
    policy = launcher.load_policy()
    for path in (LADDER, FAULT_OPUS, FAULT_FABLE):
        execution = load(path)["execution"]
        assert execution["cli_sha256"] == policy["binary"]["sha256"]
        assert execution["cli_pinned_copy"] == policy["binary"]["pinned_copy"]
        assert execution["launcher"] == "scripts/prereg/run_claude_program.py"


def first(config: dict, arm: str, phase: str = "ladder", group: str = "primary") -> dict:
    return next(t for t in launcher.sequenced_plan(config, "all")
                if t["arm"] == arm and t["phase"] == phase and t["model_group"] == group
                and t["replicate"] == 0)


def run(tmp_path: Path, config: dict, trial: dict, scenario: dict) -> dict:
    fake = write_fake_cli(tmp_path / "bin", scenario)
    return launcher.run_one(config, trial, COMMIT, root=tmp_path / "root",
                            executable=fake, config_dir=tmp_path / "profile")


def test_valid_fake_run_writes_and_revalidates_every_artifact(tmp_path):
    config = load(LADDER)
    trial = first(config, "L1")
    record = run(tmp_path, config, trial, {})
    assert record["status"] == "VALID", record.get("trace_errors")
    work = tmp_path / "root" / record["work_path"]
    for name in ("record.json", "answer.json", "native.jsonl", "model_calls.jsonl",
                 "stream.jsonl", "command.json", "settings.json", "mcp.json", "runtime.json"):
        assert (work / name).stat().st_size > 0, name
    assert json.loads((work / "record.json").read_text()) == record
    validate(json.loads((work / "answer.json").read_text()),
             json.loads((PREREG / "proposal_schema_units_896_v1.json").read_text()))
    calls = [json.loads(line) for line in (work / "model_calls.jsonl").read_text().splitlines()]
    assert {call["model"] for call in calls} == {"claude-opus-5-5"}
    assert record["session_id"] != record["run_id"]
    assert record["cohort"] == config["prereg_id"]
    assert record["trial_key"] == _trial_key(trial)
    assert record["prompt_sha256"] == hashlib.sha256((work / "input.txt").read_bytes()).hexdigest()
    rows = launcher.validated_runs(tmp_path / "root", config, [record], COMMIT)
    assert [row["status"] for row in rows] == ["VALID"]


def test_valid_tool_run_joins_real_server_receipts(tmp_path):
    config = load(LADDER)
    trial = first(config, "L2")
    record = run(tmp_path, config, trial, {"calls": [["list_evidence", {}],
                                                     ["check_evidence_integrity", {}]]})
    assert record["status"] == "VALID", record.get("trace_errors")
    assert record["evidence_calls"] == 2 and record["shared_evidence_calls"] == 2
    mcp = json.loads((tmp_path / "root" / record["work_path"] / "mcp.json").read_text())
    assert "ANTHROPIC_API_KEY" not in mcp["mcpServers"]["evidence"]["env"]
    assert launcher.validated_runs(tmp_path / "root", config, [record], COMMIT)


def test_l3_runs_three_host_mediated_children(tmp_path):
    config = load(LADDER)
    trial = first(config, "L3")
    roles = ["evidence-specialist", "genome-specialist", "audit-specialist"]
    scenario = {
        "root": {"calls": [["delegate_specialist", {"role": r, "task": "invented"}]
                           for r in roles]},
        "child": {"calls": [["list_evidence", {}]]},
    }
    record = run(tmp_path, config, trial, scenario)
    assert record["status"] == "VALID", record.get("trace_errors")
    work = tmp_path / "root" / record["work_path"]
    children = [json.loads((work / "children" / r / "record.json").read_text()) for r in roles]
    assert [c["status"] for c in children] == ["VALID"] * 3
    assert len({c["session_id"] for c in children} | {record["session_id"]}) == 4
    assert record["shared_evidence_calls"] == 3
    assert launcher.validated_runs(tmp_path / "root", config, [record], COMMIT)


def test_environment_seen_by_the_cli_is_the_allowlist(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-invented")
    monkeypatch.setenv("CLAUDECODE", "1")
    seen = tmp_path / "env.json"
    record = run(tmp_path, load(LADDER), first(load(LADDER), "L0"), {"record_env": str(seen)})
    assert record["status"] == "VALID", record.get("trace_errors")
    env = json.loads(seen.read_text())
    assert "ANTHROPIC_API_KEY" not in env and "CLAUDECODE" not in env
    assert env["CLAUDE_CONFIG_DIR"] == str(tmp_path / "profile")
    assert env["CLAUDE_CODE_DISABLE_REFUSAL_FALLBACK"] == "1"
    assert env["CLAUDE_CODE_DISABLE_NONSTREAMING_FALLBACK"] == "1"


@pytest.mark.parametrize(
    "scenario, status",
    [
        ({"mutations": ["refusal"]}, "REFUSAL"),
        ({"mutations": ["wrong_model"]}, "INVALID_TRACE"),
        ({"mutations": ["fallback_block"]}, "INVALID_TRACE"),
        ({"transcript_copies": 0}, "INVALID_TRACE"),
        ({"transcript_copies": 2}, "INVALID_TRACE"),
        ({"answer": {"factors": []}}, "INVALID_OUTPUT"),
        ({"exit_code": 1}, "MODEL_ERROR"),
    ],
)
def test_non_valid_outcomes(tmp_path, scenario, status):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L1"), scenario)
    assert record["status"] == status, record
    assert "proposal_path" not in record


def test_deadline_is_a_terminal_timeout(tmp_path):
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 2
    late = tmp_path / "late"
    record = run(tmp_path, config, first(config, "L0"),
                 {"sleep": 30, "late_marker": str(late)})
    assert record["status"] == "TIMEOUT"
    assert not late.exists()
    assert trial_blocker(first(config, "L0"), [record], 1, True, True)


def test_refusal_is_terminal_and_never_retried(tmp_path):
    config = load(LADDER)
    trial = first(config, "L1")
    record = run(tmp_path, config, trial, {"mutations": ["refusal"]})
    assert record["status"] == "REFUSAL"
    assert "terminal" in trial_blocker(trial, [record], 1, True, True)


def test_fault_only_cohort_runs_its_registered_fault_canary(tmp_path):
    config = load(FAULT_OPUS)
    trial = next(t for t in launcher.sequenced_plan(config, "all") if t["arm"] == "L0")
    assert registered_canary(config, trial) == trial
    record = run(tmp_path, config, trial, {"answer": {"evidence_assessments": [],
                                                      "downstream_decision": "invented",
                                                      "halted": False}})
    assert record["status"] == "VALID", record.get("trace_errors")
    assert record["phase"] == "fault" and record["case"] == trial["case"]


def test_batch_stops_with_exit_2_on_the_first_non_valid_record(tmp_path):
    config = load(LADDER)
    trials = launcher.filter_plan(launcher.sequenced_plan(config, "all"), arm="L1")[:2]
    fake = write_fake_cli(tmp_path / "bin", {"mutations": ["refusal"]})
    register = tmp_path / "root" / config["paths"]["results"] / "run_register.jsonl"
    code = launcher.run_batch(config, trials, COMMIT, root=tmp_path / "root",
                              executable=fake, config_dir=tmp_path / "profile",
                              previous=[], register=register, recheck=lambda: None,
                              activation=lambda trial: None)
    assert code == 2
    lines = [json.loads(line) for line in register.read_text().splitlines()]
    assert [line["status"] for line in lines] == ["REFUSAL"]
    work = tmp_path / "root" / lines[0]["work_path"]
    assert json.loads((work / "record.json").read_text()) == lines[0]


def _register(root: Path, config: dict, rows: list[dict]) -> None:
    """Write a ledger whose every row has a retained session directory and record."""
    path = root / config["paths"]["results"] / "run_register.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(_retain(root, config, r)) + "\n" for r in rows))


def _retain(root: Path, config: dict, row: dict) -> dict:
    row = {**row, "cohort": config["prereg_id"], "prereg_commit": COMMIT,
           "model": config["models"][row["model_group"]], "artifacts": {}}
    row.setdefault("run_id", "run-" + hashlib.sha256(row["trial_key"].encode()).hexdigest()[:12])
    work = Path(config["paths"]["results"]) / "sessions" / row["run_id"]
    row["work_path"] = str(work)
    (root / work).mkdir(parents=True, exist_ok=True)
    (root / work / "record.json").write_text(json.dumps(row))
    return row


def _row(trial: dict, status: str) -> dict:
    return {**trial, "trial_key": _trial_key(trial), "status": status, "trace_audited": True}


def test_fable_blocks_wait_for_every_opus_block(tmp_path):
    units, opus = load(LADDER), load(FAULT_OPUS)
    fable_trial = first(units, "L1", group="secondary")
    opus_ladder = [t for t in launcher.trial_plan(units, "all") if t["model_group"] == "primary"]
    # Every Opus ladder slot settled, the Opus fault block not yet run.
    blocker = launcher.sequence_blocker(units, fable_trial,
                                        [_row(t, "VALID") for t in opus_ladder],
                                        root=tmp_path)
    assert blocker and "agentic-prereg-claude-faults-opus-v1" in blocker
    _register(tmp_path, opus, [_row(t, "VALID") for t in launcher.trial_plan(opus, "all")])
    assert launcher.sequence_blocker(units, fable_trial,
                                     [_row(t, "VALID") for t in opus_ladder],
                                     root=tmp_path) is None
    # The Opus ladder block itself always precedes its own fault cohort.
    fault_trial = launcher.trial_plan(opus, "all")[0]
    assert launcher.sequence_blocker(opus, fault_trial, [], root=tmp_path)


def test_a_canary_harness_failure_settles_its_blocked_slots(tmp_path):
    units = load(LADDER)
    primary = [t for t in launcher.trial_plan(units, "all") if t["model_group"] == "primary"]
    rows = [_row(t, "INVALID_TRACE" if t["arm"] == "L1" and t["replicate"] == 0 else "VALID")
            for t in primary if not (t["arm"] == "L1" and t["replicate"] > 0)]
    assert launcher.block_unsettled(units, "primary", rows) == []
    # A refused canary opens its arm instead (owner decision 2026-10-10).
    refused = [{**r, "status": "REFUSAL"} if r["status"] == "INVALID_TRACE" else r
               for r in rows]
    assert len(launcher.block_unsettled(units, "primary", refused)) == 4
    rows = [r for r in rows if not (r["arm"] == "L2" and r["replicate"] == 3)]
    assert len(launcher.block_unsettled(units, "primary", rows)) == 1


def test_first_opus_block_has_no_predecessor(tmp_path):
    units = load(LADDER)
    assert launcher.sequence_blocker(units, first(units, "L1"), [], root=tmp_path) is None


ROLES = ["evidence-specialist", "genome-specialist", "audit-specialist"]


def l3(tmp_path: Path, root_calls: list) -> dict:
    config = load(LADDER)
    scenario = {"root": {"calls": root_calls}, "child": {"calls": [["list_evidence", {}]]}}
    return run(tmp_path, config, first(config, "L3"), scenario)


def delegate(role: str) -> list:
    return ["delegate_specialist", {"role": role, "task": "invented"}]


def test_prelaunch_rejection_is_counted_separately(tmp_path):
    # Codex parity (codex_delegation_audit.rejected_delegation_tasks): only an
    # out-of-bounds task refused before its later child is counted separately; a
    # premature audit request leaves the coordinator INVALID_TRACE.
    oversized = ["delegate_specialist", {"role": ROLES[0], "task": "x" * 30001}]
    record = l3(tmp_path, [oversized, *map(delegate, ROLES)])
    assert record["status"] == "VALID", record.get("trace_errors")
    assert record["delegation_argument_rejections"] == 1
    premature = l3(tmp_path / "premature", [delegate("audit-specialist"), *map(delegate, ROLES)])
    assert premature["status"] == "INVALID_TRACE"


def test_l3_without_all_three_roles_is_invalid(tmp_path):
    record = l3(tmp_path, [delegate(ROLES[0]), delegate(ROLES[1])])
    assert record["status"] == "INVALID_TRACE"
    assert any("three" in error for error in record["trace_errors"])


def test_child_identity_must_match_its_delivery(tmp_path):
    record = l3(tmp_path, list(map(delegate, ROLES)))
    assert record["status"] == "VALID", record.get("trace_errors")
    work = tmp_path / "root" / record["work_path"]
    child = work / "children" / ROLES[1] / "record.json"
    changed = {**json.loads(child.read_text()), "session_id": "invented"}
    child.write_text(json.dumps(changed))
    certification = launcher.certify(
        work, json.loads((work / "runtime.json").read_text()),
        json.loads((work / "schema.json").read_text()), launcher.load_policy(),
        role="L3", session_id=record["session_id"], exit_code=0,
    )
    assert certification["status"] == "INVALID_TRACE"


def test_claude_delegate_text_is_the_registered_one_token_change():
    from claude_evidence_server import DELEGATE, ClaudeEvidence
    from codex_evidence_server import DELEGATE as CODEX

    registered = launcher.load_policy()["l3_delegation"]
    assert DELEGATE[1] == registered["tool_description"]
    assert CODEX[1] == registered["codex_tool_description"]
    assert DELEGATE[2] == registered["tool_input_schema"] == CODEX[2]
    assert DELEGATE[1] == CODEX[1].replace("Codex", "Claude Code") != CODEX[1]
    assert issubclass(ClaudeEvidence, __import__("codex_evidence_server").CodexEvidence)


@pytest.mark.parametrize("arm, count", [("L2", 9), ("L3", 10)])
def test_server_lists_the_registered_tools(tmp_path, arm, count):
    runtime = {
        "work": str(tmp_path), "bundle": str(PREREG / "evidence_v1"), "arm": arm,
        "max_calls": 24, "budget_path": str(tmp_path / "budget.txt"), "historical": False,
        "allow_drift": False,
    }
    (tmp_path / "runtime.json").write_text(json.dumps(runtime))
    requests = "".join(json.dumps(r) + "\n" for r in (
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ))
    out = subprocess.run(
        [sys.executable, str(ROOT / "scripts/prereg/claude_evidence_server.py"),
         "--config", str(tmp_path / "runtime.json")],
        input=requests, capture_output=True, text=True, check=True, timeout=60,
    ).stdout.splitlines()
    tools = json.loads(out[1])["result"]["tools"]
    policy = launcher.load_policy()
    assert ["mcp__evidence__" + t["name"] for t in tools] == policy["allowed_tools"][arm][1:]
    if arm == "L3":
        assert tools[-1]["description"] == policy["l3_delegation"]["tool_description"]


@pytest.mark.parametrize("codex", ["agentic_prereg_codex_units_v1_1.yaml",
                                   "agentic_prereg_codex_v2_2_8.yaml"])
def test_launchers_never_accept_each_others_cohorts(no_process, monkeypatch, codex):
    with pytest.raises(ValueError, match="Claude"):
        launcher.main(["--config", str(PREREG / codex)])
    import run_codex_program

    monkeypatch.setattr(sys, "argv", ["run_codex_program.py", "--config", str(LADDER)])
    with pytest.raises(ValueError, match="Codex"):
        run_codex_program.main()


# ---------------------------------------------------------------------------
# Refusal evidence is never lost to a trace failure (review findings).
# ---------------------------------------------------------------------------

FAULT_ANSWER = {"evidence_assessments": [], "downstream_decision": "invented", "halted": False}


def test_a_refusing_l3_child_makes_the_coordinator_a_counted_refusal(tmp_path):
    """A refused specialist is a REFUSAL of the slot, reported separately, not a trace error."""
    from score_program import fault_slot_accounting

    config = load(FAULT_OPUS)
    trial = next(t for t in launcher.sequenced_plan(config, "all") if t["arm"] == "L3")
    scenario = {
        "root": {"calls": [delegate(r) for r in ROLES], "answer": FAULT_ANSWER},
        "child": {"calls": [["list_evidence", {}]], "mutations": ["refusal"]},
    }
    record = run(tmp_path, config, trial, scenario)
    work = tmp_path / "root" / record["work_path"]
    child = json.loads((work / "children" / ROLES[0] / "record.json").read_text())
    assert child["status"] == "REFUSAL"
    # The host refuses the audit role after the refusals, so a child directory is missing.
    assert not (work / "children" / ROLES[2]).exists()
    assert record["status"] == "REFUSAL", record
    assert any(e.startswith("child evidence-specialist: ") and "refusal" in e
               for e in record["refusal_evidence"]), record["refusal_evidence"]
    assert "proposal_path" not in record
    assert "terminal" in trial_blocker(trial, [record], 1, True, True,
                                       canary=registered_canary(config, trial))
    cases = json.loads((PREREG / "faults_v1.json").read_text())
    accounting = fault_slot_accounting(launcher.trial_plan(config, "all"), [record], [], cases,
                                       config=config)
    arm = next(a for a in accounting["arms"] if a["arm"] == "L3")
    assert arm["refusal"] == 1 and arm["invalid_trace"] == 0


def test_a_child_refusal_with_all_three_children_is_still_a_refusal(tmp_path):
    """Only the audit specialist refuses; every role directory exists."""
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), {
        "root": {"calls": [delegate(r) for r in ROLES]},
        "child": {"calls": [["list_evidence", {}]]},
        "child_by_role": {"audit-specialist": {"mutations": ["refusal_stop_reason"]}},
    })
    assert record["status"] == "REFUSAL", record
    assert any(e.startswith("child audit-specialist: ") for e in record["refusal_evidence"])


@pytest.mark.parametrize("copies", [0, 2])
@pytest.mark.parametrize("mutation", ["refusal", "safety_stop"])
def test_stream_refusal_survives_a_missing_or_duplicate_native_transcript(
    tmp_path, copies, mutation
):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L1"),
                 {"mutations": [mutation], "transcript_copies": copies})
    assert record["status"] == "REFUSAL", record
    assert record["refusal_evidence"]
    assert any("native transcript" in e for e in record["trace_errors"])


# ---------------------------------------------------------------------------
# BLOCKED_SERVICE is retryable only for a clean zero-usage service failure.
# ---------------------------------------------------------------------------

SERVICE = {"service_error": True, "exit_code": 1}


@pytest.mark.parametrize("extra", [{}, {"transcript_copies": 0}])
def test_a_zero_usage_service_error_is_a_retryable_blocked_service(tmp_path, extra):
    config = load(LADDER)
    trial = first(config, "L1")
    record = run(tmp_path, config, trial, {**SERVICE, **extra})
    assert record["status"] == "BLOCKED_SERVICE", record
    assert trial_blocker(trial, [record], 1, True, True) is None


@pytest.mark.parametrize("extra", [
    {"mutations": ["fallback_event"]},
    {"mutations": ["claude_md_attachment"]},
    {"mutations": ["extra_tool"]},
    {"mutations": ["foreign_session"]},
    {"mutations": ["system_mismatch"]},
    {"transcript_copies": 2},
])
def test_a_zero_usage_cli_error_with_an_audit_violation_is_terminal(tmp_path, extra):
    config = load(LADDER)
    trial = first(config, "L1")
    record = run(tmp_path, config, trial, {**SERVICE, **extra})
    assert record["status"] == "INVALID_TRACE", record
    assert "terminal" in trial_blocker(trial, [record], 1, True, True)


# ---------------------------------------------------------------------------
# In-session structured-output feedback is INVALID_OUTPUT (fresh retry, no feedback).
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("scenario", [
    {"rejected_outputs": [[{"factors": "not-an-array"},
                           "Output does not match required schema: root: invented"]]},
    {"mutations": ["enforcement_nudge"]},
])
def test_in_session_structured_output_feedback_is_invalid_output(tmp_path, scenario):
    config = load(LADDER)
    trial = first(config, "L1")
    record = run(tmp_path, config, trial, scenario)
    assert record["status"] == "INVALID_OUTPUT", record
    assert "feedback" in record["error"]
    assert record["structured_output_feedback"]
    assert "proposal_path" not in record
    assert trial_blocker(trial, [record], 1, True, True) is None  # one fresh retry
    assert "retry limit" in trial_blocker(trial, [record, record], 1, True, True)


def test_run_mode_requires_the_owner_acknowledged_account_email_disclosure(
    tmp_path, monkeypatch
):
    def refuse(*args, **kwargs):
        raise AssertionError("a gate was bypassed")

    monkeypatch.setattr(launcher, "check_frozen_protocol", lambda *a: COMMIT)
    monkeypatch.setattr(launcher, "require_config_member", lambda *a: None)
    monkeypatch.setattr(launcher, "verify_binary", refuse)
    monkeypatch.setattr(launcher, "run_one", refuse)
    receipt = json.loads((PREREG / "ANTHROPIC_PAYLOAD_APPROVAL_20261006.json").read_text())
    receipt["account_email_disclosure"]["owner_acknowledged"] = False
    path = tmp_path / "receipt.json"
    path.write_text(json.dumps(receipt))
    monkeypatch.setattr(launcher, "PAYLOAD_RECEIPT", path)
    profile = tmp_path / "profile"
    profile.mkdir()
    register_profile(monkeypatch, profile)
    argv = ["--config", str(LADDER), "--run", "--model-group", "primary",
            "--claude-config-dir", str(profile)]
    with pytest.raises(ValueError, match="email"):
        launcher.main(argv)
    receipt["account_email_disclosure"]["owner_acknowledged"] = True
    path.write_text(json.dumps(receipt))
    with pytest.raises(AssertionError, match="bypassed"):
        launcher.main(argv)


# ---------------------------------------------------------------------------
# Dedicated config directory and per-block activation receipt (review finding).
# ---------------------------------------------------------------------------

def _profile(tmp_path: Path, name: str = "dedicated") -> Path:
    profile = tmp_path / name
    (profile / "projects").mkdir(parents=True)
    (profile / ".claude.json").write_text("{}")
    return profile


def test_a_clean_dedicated_config_dir_is_accepted(tmp_path):
    profile = _profile(tmp_path)
    (profile / "plugins").mkdir()
    (profile / "plugins" / "installed_plugins.json").write_text('{"version": 2, "plugins": {}}')
    home = tmp_path / "home"
    assert launcher.check_config_dir(profile, environ={}, home=home) == profile.resolve()


@pytest.mark.parametrize("entry", ["CLAUDE.md", "settings.json", "settings.local.json",
                                   "skills/x/SKILL.md", "agents/a.md", "commands/c.md",
                                   "hooks/h.py", "output-styles/o.md",
                                   "plugins/installed_plugins.json"])
def test_a_config_dir_with_user_instructions_or_extensions_is_refused(tmp_path, entry):
    profile = _profile(tmp_path)
    path = profile / entry
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"version": 2, "plugins": {"p@m": []}}' if "plugins" in entry else "x")
    with pytest.raises(ValueError, match="config dir"):
        launcher.check_config_dir(profile, environ={}, home=tmp_path / "home")


def test_a_settings_symlink_is_refused(tmp_path):
    profile = _profile(tmp_path)
    target = tmp_path / "daily-settings.json"
    target.write_text("{}")
    (profile / "settings.json").symlink_to(target)
    with pytest.raises(ValueError, match="config dir"):
        launcher.check_config_dir(profile, environ={}, home=tmp_path / "home")


@pytest.mark.parametrize("which", [".claude", ".claude-work", "env"])
def test_the_operators_own_profile_is_refused_even_through_a_symlink(tmp_path, which):
    home = tmp_path / "home"
    daily = _profile(home, which if which != "env" else "custom-profile")
    link = tmp_path / "link"
    link.symlink_to(daily)
    environ = {"CLAUDE_CONFIG_DIR": str(daily)} if which == "env" else {}
    with pytest.raises(ValueError, match="operator"):
        launcher.check_config_dir(link, environ=environ, home=home)


def test_run_mode_refuses_the_daily_profile_before_any_gate(tmp_path, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a later gate was reached")

    monkeypatch.setattr(launcher, "check_frozen_protocol", refuse)
    profile = _profile(tmp_path)
    (profile / "CLAUDE.md").write_text("x")
    with pytest.raises(ValueError, match="config dir"):
        launcher.main(["--config", str(LADDER), "--run", "--claude-config-dir", str(profile)])


def _activation(config: dict, order: int, profile: Path, **extra) -> dict:
    block = next(b for b in config["execution_sequence"]["blocks"] if b["order"] == order)
    policy = launcher.load_policy()
    receipt = {
        "schema_version": 1, "cohort": block["cohort"], "block_order": order,
        "model_group": block["model_group"], "model": block["model"], "tag_commit": COMMIT,
        "claude_config_dir": str(profile.resolve()), "model_calls": 0,
        "inventory_verified": True, "session_tree_empty": True,
        "binary": {"path": str(Path(policy["binary"]["pinned_copy"]).expanduser()),
                   "sha256": policy["binary"]["sha256"],
                   "version_output": policy["binary"]["version_output"]},
        "auth_status_redacted": {"loggedIn": True, "authMethod": "claude.ai",
                                 "apiProvider": "firstParty"},
        "recorded_at": "2026-10-07T00:00:00+00:00",
    }
    receipt.update(extra)
    return receipt


def _write_activation(root: Path, config: dict, receipt: dict) -> Path:
    path = launcher.activation_path(config, receipt["block_order"], root=root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt))
    return path


def test_each_trial_requires_its_blocks_activation_receipt(tmp_path):
    units = load(LADDER)
    profile = _profile(tmp_path)
    opus, fable = first(units, "L1"), first(units, "L1", group="secondary")
    policy = registered(profile)
    check = lambda trial, directory=profile: launcher.require_activation(  # noqa: E731
        units, trial, COMMIT, directory, root=tmp_path, policy=policy)
    with pytest.raises(ValueError, match="activation receipt"):
        check(opus)
    _write_activation(tmp_path, units, _activation(units, 1, profile))
    check(opus)
    with pytest.raises(ValueError, match="activation receipt"):
        check(fable)  # block 3 has no receipt yet
    other = _profile(tmp_path, "other")
    with pytest.raises(ValueError, match="config dir"):
        check(opus, other)
    for change in ({"tag_commit": "1" * 40}, {"model_calls": 1}, {"model": "claude-fable-5-1"},
                   {"binary": {"path": "/x", "sha256": "0" * 64, "version_output": "x"}},
                   {"inventory_verified": False}, {"auth_status_redacted": {}}):
        _write_activation(tmp_path, units, _activation(units, 1, profile, **change))
        with pytest.raises(ValueError, match="activation receipt"):
            check(opus)


def test_the_account_switch_block_must_record_the_switch(tmp_path):
    units = load(LADDER)
    profile = _profile(tmp_path)
    fable = first(units, "L1", group="secondary")
    policy = registered(profile)
    # Block 3 follows block 1 of the same cohort; here block 1 left no attempt (#1329).
    prior = {"after_blocks": [1], "register_records": 0,
             "register_sha256": hashlib.sha256(b"").hexdigest(), "session_dirs": 0,
             "all_accounted": True}
    _write_activation(tmp_path, units, _activation(units, 3, profile, prior_sessions=prior))
    with pytest.raises(ValueError, match="account switch"):
        launcher.require_activation(units, fable, COMMIT, profile, root=tmp_path, policy=policy)
    switch = {"after_block": 2, "recorded_at": "2026-10-08T00:00:00+00:00",
              "unchanged": ["binary", "flags", "environment_allowlist", "prompts", "budgets"]}
    _write_activation(tmp_path, units, _activation(units, 3, profile, account_switch=switch,
                                                   prior_sessions=prior))
    launcher.require_activation(units, fable, COMMIT, profile, root=tmp_path, policy=policy)


def test_run_batch_checks_the_activation_before_every_session(tmp_path, monkeypatch):
    config = load(LADDER)
    trials = [first(config, "L1")]
    monkeypatch.setattr(launcher, "run_one", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("a session started")))

    def missing(trial):
        raise ValueError("activation receipt missing for " + _trial_key(trial))

    register = tmp_path / "root" / "run_register.jsonl"
    with pytest.raises(ValueError, match="activation receipt"):
        launcher.run_batch(config, trials, COMMIT, root=tmp_path / "root", executable="x",
                           config_dir=tmp_path, previous=[], register=register,
                           recheck=lambda: None, activation=missing)
    assert not register.exists()


# ---------------------------------------------------------------------------
# Batch stop, binary digest, fault-only canary in run_batch, identities (review).
# ---------------------------------------------------------------------------

def _batch(tmp_path: Path, config: dict, trials: list[dict], scenario: dict,
           previous: list[dict] | None = None) -> tuple[int, list[dict]]:
    fake = write_fake_cli(tmp_path / "bin", scenario)
    register = tmp_path / "root" / config["paths"]["results"] / "run_register.jsonl"
    code = launcher.run_batch(config, trials, COMMIT, root=tmp_path / "root",
                              executable=fake, config_dir=tmp_path / "profile",
                              previous=list(previous or []), register=register,
                              recheck=lambda: None, activation=lambda trial: None)
    lines = ([json.loads(line) for line in register.read_text().splitlines()]
             if register.exists() else [])
    return code, lines


def test_the_batch_stops_after_a_non_valid_record_even_when_the_next_slot_is_eligible(
    tmp_path,
):
    config = load(LADDER)
    trials = [first(config, "L1"), first(config, "L0")]  # two unblocked replicate-0 slots
    code, lines = _batch(tmp_path, config, trials, {"mutations": ["refusal"]})
    assert code == 2
    assert [line["trial_key"] for line in lines] == [_trial_key(trials[0])]


def test_the_pinned_binary_bytes_must_match_the_registered_digest(tmp_path):
    binary = _binary(tmp_path)
    config = load(LADDER)
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    config["execution"].update(cli_pinned_copy=str(binary), cli_sha256=digest)
    policy = launcher.load_policy()
    policy["binary"]["sha256"] = digest
    assert launcher.verify_binary(config, policy) == binary
    # Same --version output, different bytes: config and policy still agree.
    binary.write_text("#!/bin/sh\n# replaced\necho '2.1.292 (Claude Code)'\n")
    with pytest.raises(ValueError, match="sha256 differs"):
        launcher.verify_binary(config, policy)


def test_run_batch_lets_the_fault_only_canary_open_its_arm(tmp_path):
    units, opus = load(LADDER), load(FAULT_OPUS)
    # Block 1 (claude-opus-5-5 ladder) is settled, so block 2 may run.
    _register(tmp_path / "root", units,
              [_row(t, "VALID") for t in launcher.trial_plan(units, "all")
               if t["model_group"] == "primary"])
    plan = launcher.sequenced_plan(opus, "all")
    l0 = [t for t in plan if t["arm"] == "L0"][:2]
    assert registered_canary(opus, l0[1]) == l0[0] != l0[1]
    # The registered order runs the L2 and L3 slots before the first L0 slot.
    earlier = [_retain(tmp_path / "root", opus, _row(t, "VALID"))
               for t in plan[:plan.index(l0[0])]]
    code, lines = _batch(tmp_path, opus, l0, {"answer": FAULT_ANSWER}, previous=earlier)
    assert code == 0, lines
    assert [line["trial_key"] for line in lines] == [_trial_key(t) for t in l0]
    assert [line["status"] for line in lines] == ["VALID", "VALID"]


@pytest.mark.parametrize("change", [{"fallback_models": ["claude-opus-5"]},
                                    {"cli_sha256": "0" * 64}, {"cli_version": "2.1.300"}])
def test_check_config_rejects_fallbacks_and_another_binary(change):
    config = load(LADDER)
    config["execution"].update(change)
    with pytest.raises(ValueError, match="registered Claude Code cohorts"):
        launcher.check_config(config, launcher.load_policy())


@pytest.fixture
def valid_record(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L1"), {})
    assert record["status"] == "VALID", record.get("trace_errors")
    return config, record, tmp_path / "root"


@pytest.mark.parametrize("change", [{"model": "claude-fable-5-1"},
                                    {"cohort": "agentic-prereg-claude-faults-opus-v1"},
                                    {"prereg_commit": "1" * 40}, {"trial_key": "ladder:L1"}])
def test_validated_runs_rejects_another_identity(valid_record, change):
    config, record, root = valid_record
    with pytest.raises(ValueError, match="identity"):
        launcher.validated_runs(root, config, [{**record, **change}], COMMIT)


def test_validated_runs_rejects_a_carry_forward_file(valid_record):
    config, record, root = valid_record
    config["paths"]["carry_forward"] = "provenance/invented_carry_forward.json"
    with pytest.raises(ValueError, match="carry no prior attempt"):
        launcher.validated_runs(root, config, [record], COMMIT)


def test_validated_runs_reaudits_a_valid_trace(valid_record):
    config, record, root = valid_record
    work = root / record["work_path"]
    native = work / "native.jsonl"
    rows = [json.loads(line) for line in native.read_text().splitlines()]
    for row in rows:
        if row.get("type") == "assistant":
            row["effort"] = "medium"
    native.write_text("".join(json.dumps(r) + "\n" for r in rows))
    # Keep the artifact inventory consistent so that only the re-audit can fail.
    name = str(native.relative_to(root))
    record = {**record, "artifacts": {**record["artifacts"],
                                      name: hashlib.sha256(native.read_bytes()).hexdigest()}}
    (work / "record.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match="no longer validates"):
        launcher.validated_runs(root, config, [record], COMMIT)


def test_cohorts_must_agree_on_the_registered_sequence(tmp_path):
    units = load(LADDER)
    config_root = tmp_path / "checkout"
    (config_root / "provenance/prereg").mkdir(parents=True)
    for path in (LADDER, FAULT_OPUS, FAULT_FABLE):
        config = load(path)
        if path == FAULT_OPUS:
            config["execution_sequence"] = copy.deepcopy(config["execution_sequence"])
            config["execution_sequence"]["blocks"].reverse()
        (config_root / "provenance/prereg" / path.name).write_text(yaml.safe_dump(config))
    primary = [_row(t, "VALID") for t in launcher.trial_plan(units, "all")
               if t["model_group"] == "primary"]
    with pytest.raises(ValueError, match="disagree"):
        launcher.sequence_blocker(units, first(units, "L1", group="secondary"), primary,
                                  root=tmp_path, config_root=config_root)


def test_a_session_over_the_shared_evidence_budget_is_invalid(tmp_path, monkeypatch):
    real = launcher.run_model

    def over_budget(work, *args, **kwargs):
        record = real(work, *args, **kwargs)
        (work / "evidence_call_budget.txt").write_text("25")
        return record

    monkeypatch.setattr(launcher, "run_model", over_budget)
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L2"), {"calls": [["list_evidence", {}]]})
    assert record["status"] == "INVALID_TRACE"
    assert "shared evidence budget exceeded" in record["trace_errors"]
    assert "proposal_path" not in record


def test_the_registered_receipt_satisfies_the_email_gate(tmp_path, monkeypatch):
    """The owner acknowledged the disclosure on 2026-10-07; the gate now passes."""
    launcher.require_disclosures_acknowledged()

    def refuse(*args, **kwargs):
        raise AssertionError("bypassed: the email gate passed")

    monkeypatch.setattr(launcher, "check_frozen_protocol", lambda *a: COMMIT)
    monkeypatch.setattr(launcher, "require_config_member", lambda *a: None)
    monkeypatch.setattr(launcher, "verify_binary", refuse)
    monkeypatch.setattr(launcher, "run_one", refuse)
    profile = _profile(tmp_path)
    register_profile(monkeypatch, profile)
    with pytest.raises(AssertionError, match="email gate passed"):
        launcher.main(["--config", str(LADDER), "--run", "--model-group", "primary",
                       "--claude-config-dir", str(profile)])


@pytest.mark.parametrize("path", [LADDER, FAULT_OPUS, FAULT_FABLE])
def test_run_still_refuses_until_the_tag_exists(tmp_path, monkeypatch, path):
    """The acknowledgement opens only the email gate; a missing tag still refuses.

    The tag lookup runs against a temporary repository without the tag, so the test
    keeps passing in checkouts (including the detached tag checkout) where the
    published tags exist.
    """
    from run_program import check_frozen_protocol

    launcher.require_disclosures_acknowledged()

    def refuse(*args, **kwargs):
        raise AssertionError("a gate after the tag was reached")

    for name in ("require_config_member", "require_disclosures_acknowledged",
                 "verify_binary", "run_one", "run_batch", "execute"):
        monkeypatch.setattr(launcher, name, refuse)
    untagged = tmp_path / "untagged"
    untagged.mkdir()
    subprocess.run(["git", "-C", str(untagged), "init", "-q"], check=True)
    seen = []

    def lookup(root, inventory, tag):
        seen.append((root, inventory, tag))
        return check_frozen_protocol(untagged, untagged / inventory.relative_to(root), tag)

    monkeypatch.setattr(launcher, "check_frozen_protocol", lookup)
    config = load(path)
    tag = config["execution"]["requires_tag"]
    profile = _profile(tmp_path)
    register_profile(monkeypatch, profile)
    with pytest.raises(ValueError, match="tag is absent: " + tag):
        launcher.main(["--config", str(path), "--run", "--model-group", "primary",
                       "--claude-config-dir", str(profile)])
    assert seen == [(launcher.ROOT, launcher.ROOT / config["paths"]["protocol_inventory"], tag)]


# ---------------------------------------------------------------------------
# Pre-tag review (#1332, #1333, #1334, #1335, #1340, #1341, #1345).
# ---------------------------------------------------------------------------

L3_CHILD_REFUSES = {
    "root": {"calls": [delegate(r) for r in ROLES]},
    "child": {"calls": [["list_evidence", {}]]},
    "child_by_role": {"evidence-specialist": {"mutations": ["refusal"]}},
}


def test_a_child_refusal_survives_a_coordinator_timeout(tmp_path):
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 15
    scenario = {**L3_CHILD_REFUSES, "root": {**L3_CHILD_REFUSES["root"], "sleep": 120}}
    record = run(tmp_path, config, first(config, "L3"), scenario)
    assert record["status"] == "REFUSAL", record
    assert record["interrupted_as"] == "TIMEOUT"
    assert any(e.startswith("child evidence-specialist") for e in record["refusal_evidence"])


def test_a_child_refusal_survives_a_root_cleanup_failure(tmp_path, monkeypatch):
    real_execute = launcher.execute

    def execute(command, prompt, work, *, env, deadline, child=False):
        real_execute(command, prompt, work, env=env, deadline=deadline, child=child)
        raise subprocess.SubprocessError("invented cleanup failure")

    monkeypatch.setattr(launcher, "execute", execute)
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), L3_CHILD_REFUSES)
    assert record["status"] == "REFUSAL", record
    assert record["interrupted_as"] == "MODEL_ERROR"


def test_a_refusal_before_a_timeout_is_a_refusal(tmp_path):
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 3
    record = run(tmp_path, config, first(config, "L0"), {"mutations": ["refusal"],
                                                         "sleep": 60})
    assert record["status"] == "REFUSAL", record
    assert record["interrupted_as"] == "TIMEOUT"


def test_an_unreadable_stream_still_reports_the_refusal(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L0"), {"mutations": ["refusal"]})
    work = tmp_path / "root" / record["work_path"]
    stream = work / "stream.jsonl"
    stream.write_text(stream.read_text() + "{truncated\n")
    out = launcher.certify(work, json.loads((work / "runtime.json").read_text()),
                           json.loads((work / "schema.json").read_text()),
                           launcher.load_policy(), role="L0",
                           session_id=record["session_id"], exit_code=0)
    assert out["status"] == "REFUSAL", out
    assert any(e.startswith("stream:") for e in out["trace_errors"])


def test_usage_in_the_native_transcript_alone_is_never_blocked_service(tmp_path):
    config = load(LADDER)
    trial = first(config, "L1")
    record = run(tmp_path, config, trial, {"mutations": ["crash_after_native_usage"],
                                           "exit_code": 1})
    assert record["status"] == "MODEL_ERROR", record
    assert "terminal" in trial_blocker(trial, [record], 1, True, True)


def test_an_os_error_after_launch_is_judged_by_the_recorded_usage(tmp_path, monkeypatch):
    real_execute = launcher.execute

    def execute(command, prompt, work, *, env, deadline, child=False):
        real_execute(command, prompt, work, env=env, deadline=deadline, child=child)
        raise PermissionError("invented: the process group cannot be signalled")

    monkeypatch.setattr(launcher, "execute", execute)
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L0"), {})
    assert record["status"] == "MODEL_ERROR", record


def test_an_os_error_before_any_launch_stays_a_retryable_blocked_service(tmp_path,
                                                                        monkeypatch):
    def execute(command, prompt, work, *, env, deadline, child=False):
        raise FileNotFoundError("invented: no executable")

    monkeypatch.setattr(launcher, "execute", execute)
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L0"), {})
    assert record["status"] == "BLOCKED_SERVICE", record
    assert launcher.validated_runs(tmp_path / "root", config, [record], COMMIT)


def test_validated_runs_rechecks_that_a_blocked_service_recorded_no_usage(tmp_path,
                                                                          monkeypatch):
    monkeypatch.setattr(launcher, "certify", lambda *a, **k: {
        "status": "BLOCKED_SERVICE", "trace_errors": [], "refusal_evidence": []})
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L0"), {"exit_code": 1})
    monkeypatch.undo()
    assert record["status"] == "BLOCKED_SERVICE"
    with pytest.raises(ValueError, match="usage"):
        launcher.validated_runs(tmp_path / "root", config, [record], COMMIT)


def test_a_cli_failure_never_hides_a_fallback_marker(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L1"),
                 {"mutations": ["fallback_event"], "exit_code": 1})
    assert record["status"] == "INVALID_TRACE", record


def test_a_budget_overflow_never_relabels_a_refusal(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "budget_errors",
                        lambda calls, limit: ["shared evidence budget exceeded"])
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L0"), {"mutations": ["refusal"]})
    assert record["status"] == "REFUSAL"
    assert "shared evidence budget exceeded" in record["trace_errors"]


def test_receipts_must_account_for_the_shared_evidence_budget(tmp_path, monkeypatch):
    real_run_model = launcher.run_model

    def inflate(work, *args, **kwargs):
        record = real_run_model(work, *args, **kwargs)
        (work / "evidence_call_budget.txt").write_text("5")
        return record

    monkeypatch.setattr(launcher, "run_model", inflate)
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L2"), {"calls": [["list_evidence", {}]]})
    assert record["status"] == "INVALID_TRACE"
    assert any("receipts" in e and "budget" in e for e in record["trace_errors"])


def _block(config: dict, group: str = "primary") -> list[dict]:
    return launcher.filter_plan(launcher.sequenced_plan(config, "all"), model_group=group)


def test_settled_slots_are_never_pending_and_the_block_resumes_in_order():
    config = load(LADDER)
    block = _block(config)
    rows = [_row(t, "VALID") for t in block[:4]] + [_row(block[4], "REFUSAL")]
    pending = launcher.pending_trials(config, block, rows)
    assert pending[0] == block[5] and block[4] not in pending
    assert len(pending) == len(block) - 5
    # A slot with a retry left is pending again, in its registered place.
    rows[-1] = _row(block[4], "INVALID_OUTPUT")
    assert launcher.pending_trials(config, block, rows)[0] == block[4]
    rows.append(_row(block[4], "INVALID_OUTPUT"))
    assert launcher.pending_trials(config, block, rows)[0] == block[5]
    # A canary that ended in a harness failure settles the slots it gates.
    rows = [_row(block[0], "MODEL_ERROR")] + [_row(t, "VALID") for t in block[1:4]]
    gated = [t for t in block if t["arm"] == block[0]["arm"] and t["replicate"] > 0]
    assert not set(map(_trial_key, gated)) & set(map(_trial_key, launcher.pending_trials(
        config, block, rows)))


def test_after_a_refusal_the_next_run_resumes_with_the_next_slot(tmp_path):
    config = load(LADDER)
    block = _block(config)
    root = tmp_path / "root"
    previous = [_retain(root, config, _row(t, "VALID")) for t in block[:4]]
    previous.append(_retain(root, config, _row(block[4], "REFUSAL")))
    pending = launcher.pending_trials(config, block, previous)
    code, lines = _batch(tmp_path, config, pending[:1], {}, previous=previous)
    assert code == 0, lines
    assert [line["trial_key"] for line in lines] == [_trial_key(block[5])]


def test_no_slot_runs_ahead_of_an_unsettled_earlier_slot_of_its_block(tmp_path):
    config = load(LADDER)
    block = _block(config)
    code, lines = _batch(tmp_path, config, [block[1]], {})
    assert code == 2 and lines == []
    root = tmp_path / "root"
    previous = [_retain(root, config, _row(block[0], "INVALID_OUTPUT"))]
    code, lines = _batch(tmp_path, config, [block[1]], {}, previous=previous)
    assert code == 2 and lines == []


def test_run_mode_refuses_an_arm_filter(no_process, capsys):
    with pytest.raises(SystemExit):
        launcher.main(["--config", str(LADDER), "--run", "--arm", "L0", "--model-group",
                       "primary", "--claude-config-dir", "/nonexistent"])
    assert "--arm" in capsys.readouterr().err
    # Plan mode keeps the filter.
    assert launcher.main(["--config", str(LADDER), "--arm", "L0"]) == 0


def test_an_earlier_cohorts_ledger_must_match_its_retained_sessions(tmp_path):
    units, opus = load(LADDER), load(FAULT_OPUS)
    fable_trial = first(units, "L1", group="secondary")
    opus_ladder = [_row(t, "VALID") for t in _block(units)]
    _register(tmp_path, opus, [_row(t, "VALID") for t in launcher.trial_plan(opus, "all")])
    assert launcher.sequence_blocker(units, fable_trial, opus_ladder, root=tmp_path) is None
    register = tmp_path / opus["paths"]["results"] / "run_register.jsonl"
    rows = [json.loads(line) for line in register.read_text().splitlines()]
    # A relabelled row no longer matches its retained record.
    relabelled = [{**rows[0], "status": "REFUSAL"}, *rows[1:]]
    register.write_text("".join(json.dumps(r) + "\n" for r in relabelled))
    with pytest.raises(ValueError, match="retained"):
        launcher.sequence_blocker(units, fable_trial, opus_ladder, root=tmp_path)
    # A row whose session directory is gone is not an accounted attempt.
    register.write_text("".join(json.dumps(r) + "\n" for r in rows))
    (tmp_path / rows[1]["work_path"] / "record.json").unlink()
    (tmp_path / rows[1]["work_path"]).rmdir()
    with pytest.raises(ValueError, match="session"):
        launcher.sequence_blocker(units, fable_trial, opus_ladder, root=tmp_path)


# ---------------------------------------------------------------------------
# Owner decision 2026-10-10: a canary that ended as a model outcome with no harness
# violation opens its arm; a harness failure keeps the arm closed.
# ---------------------------------------------------------------------------

def _canary_rows(block: list[dict], status: str, **extra) -> list[dict]:
    rows = [{**_row(block[0], status), **extra}]
    if status == "INVALID_OUTPUT_TWICE":
        rows = [_row(block[0], "INVALID_OUTPUT"), _row(block[0], "INVALID_OUTPUT")]
    return rows + [_row(t, "VALID") for t in block[1:4]]


@pytest.mark.parametrize("status, extra, state", [
    ("REFUSAL", {"trace_violations": []}, "OPEN"),
    ("TIMEOUT", {}, "OPEN"),
    ("INVALID_OUTPUT_TWICE", {}, "OPEN"),
    ("REFUSAL", {"trace_violations": ["model_fallback event"]}, "CLOSED"),
    ("INVALID_TRACE", {}, "CLOSED"),
    ("MODEL_ERROR", {}, "CLOSED"),
    ("INVALID_OUTPUT", {}, "PENDING"),
    ("BLOCKED_SERVICE", {}, "PENDING"),
])
def test_a_canary_model_outcome_opens_its_arm_and_a_harness_failure_closes_it(status, extra,
                                                                           state):
    config = load(LADDER)
    block = _block(config)
    rows = _canary_rows(block, status, **extra)
    assert launcher.canary_state(config, block[0], rows) == state
    gated = [t for t in block if t["arm"] == block[0]["arm"] and t["replicate"] > 0]
    pending = {_trial_key(t) for t in launcher.pending_trials(config, block, rows)}
    if state == "CLOSED":
        assert not pending & {_trial_key(t) for t in gated}
    else:
        assert {_trial_key(t) for t in gated} <= pending
    blocker = launcher.claude_trial_blocker(config, gated[0], rows)
    assert (blocker is None) is (state == "OPEN"), blocker


def test_after_a_refused_canary_the_arm_runs_in_order(tmp_path):
    config = load(LADDER)
    block = _block(config)
    root = tmp_path / "root"
    previous = [_retain(root, config, {**_row(block[0], "REFUSAL"), "trace_violations": []})]
    previous += [_retain(root, config, _row(t, "VALID")) for t in block[1:4]]
    pending = launcher.pending_trials(config, block, previous)
    assert pending[0] == block[4] and block[4]["arm"] == block[0]["arm"]
    code, lines = _batch(tmp_path, config, pending[:1], {}, previous=previous)
    assert code == 0, lines
    assert [line["status"] for line in lines] == ["VALID"]


def test_a_refused_fault_canary_opens_the_other_fault_slots_of_its_arm(tmp_path):
    opus = load(FAULT_OPUS)
    plan = launcher.sequenced_plan(opus, "all")
    rows = [{**_row(plan[0], "REFUSAL"), "trace_violations": []}]
    assert launcher.claude_trial_blocker(opus, plan[1], rows) is None
    assert launcher.pending_trials(opus, plan, rows)[0] == plan[1]


# ---------------------------------------------------------------------------
# Second review round (#K1, #K4): interrupted sessions and activation.
# ---------------------------------------------------------------------------

def test_a_launcher_error_never_makes_a_violating_session_retryable(tmp_path, monkeypatch):
    real_execute = launcher.execute

    def execute(command, prompt, work, *, env, deadline, child=False):
        real_execute(command, prompt, work, env=env, deadline=deadline, child=child)
        raise PermissionError("invented: the process group cannot be signalled")

    monkeypatch.setattr(launcher, "execute", execute)
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L0"),
                 {"service_error": True, "mutations": ["init_plugins"]})
    assert record["status"] == "INVALID_TRACE", record
    assert record["interrupted_as"] == "BLOCKED_SERVICE"


def test_a_violation_before_a_timeout_is_an_invalid_trace(tmp_path):
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 3
    record = run(tmp_path, config, first(config, "L0"),
                 {"mutations": ["fallback_event"], "sleep": 60})
    assert record["status"] == "INVALID_TRACE", record
    assert record["interrupted_as"] == "TIMEOUT"


def test_a_refusal_found_only_in_a_truncated_transcript_still_decides(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L0"), {"mutations": ["stop_details_refusal"]})
    assert record["status"] == "REFUSAL"
    work = tmp_path / "root" / record["work_path"]
    native = work / "native.jsonl"
    native.write_text(native.read_text() + '{"type": "assistant", "trunc')
    out = launcher.certify(work, json.loads((work / "runtime.json").read_text()),
                           json.loads((work / "schema.json").read_text()),
                           launcher.load_policy(), role="L0",
                           session_id=record["session_id"], exit_code=None)
    assert out["status"] == "REFUSAL", out


def test_a_child_killed_at_the_deadline_still_gives_up_its_refusal(tmp_path):
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 30  # room for a loaded machine (#1363)
    scenario = {
        "root": {"calls": [delegate(r) for r in ROLES]},
        "child": {"calls": [["list_evidence", {}]]},
        "child_by_role": {"evidence-specialist": {"mutations": ["stop_details_refusal"],
                                                  "sleep": 120}},
    }
    record = run(tmp_path, config, first(config, "L3"), scenario)
    assert record["status"] == "REFUSAL", record
    assert any(e.startswith("child evidence-specialist") for e in record["refusal_evidence"])


def test_a_truncated_file_is_never_read_as_zero_usage(tmp_path):
    work = tmp_path / "w"
    work.mkdir()
    (work / "native.jsonl").write_text('{"type": "assistant", "message": {"usage": {"input_')
    assert launcher.work_usage_seen(work) is True
    assert launcher.work_usage_seen(tmp_path / "empty-missing") is False


def test_an_output_failure_without_model_usage_is_a_retryable_invalid_output(tmp_path):
    config = load(LADDER)
    trial = first(config, "L0")
    record = run(tmp_path, config, trial, {"mutations": ["structured_output_rejected"],
                                           "exit_code": 1})
    assert record["status"] == "INVALID_OUTPUT", record
    assert trial_blocker(trial, [record], 1, True, True) is None


def test_an_unreadable_budget_file_is_a_trace_error_not_a_crash(tmp_path, monkeypatch):
    real_run_model = launcher.run_model

    def garble(work, *args, **kwargs):
        record = real_run_model(work, *args, **kwargs)
        (work / "evidence_call_budget.txt").write_text("1\x00")
        return record

    monkeypatch.setattr(launcher, "run_model", garble)
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L2"), {"calls": [["list_evidence", {}]]})
    assert record["status"] == "INVALID_TRACE"
    assert any("budget" in e for e in record["trace_errors"])


def test_the_post_session_rule_is_one_function(tmp_path):
    record = {"status": "VALID", "proposal_path": "x"}
    work = tmp_path
    (work / "evidence_call_budget.txt").write_text("2")
    out = launcher.post_session_rule(record, work, max_calls=24)
    assert out["status"] == "INVALID_TRACE" and "proposal_path" not in out
    refusal = launcher.post_session_rule({"status": "REFUSAL"}, work, max_calls=24)
    assert refusal["status"] == "REFUSAL" and refusal["trace_errors"]


# ---------------------------------------------------------------------------
# Third review (#1356): a harness violation anywhere in the canary's trace closes its arm.
# ---------------------------------------------------------------------------

CHILD_VIOLATION = {"audit-specialist": {"mutations": ["fallback_event"]}}


def _l3_canary(config: dict) -> dict:
    phase = "ladder" if "ladder" in config["registered_phases"] else "fault"
    return first(config, "L3", phase=phase)


def _l3_with_violating_child(tmp_path: Path, config: dict, root: dict) -> dict:
    answer = {} if "ladder" in config["registered_phases"] else {"answer": FAULT_ANSWER}
    return run(tmp_path, config, _l3_canary(config), {
        "root": {"calls": [delegate(r) for r in ROLES], **answer, **root},
        "child": {"calls": [["list_evidence", {}]]},
        "child_by_role": CHILD_VIOLATION,
    })


@pytest.mark.parametrize("cohort", [LADDER, FAULT_OPUS])
@pytest.mark.parametrize("root, status", [
    ({"mutations": ["refusal"]}, "REFUSAL"),
    ({"exit_code": 1}, "INVALID_TRACE"),
])
def test_a_child_violation_reaches_the_coordinators_trace_violations(tmp_path, root, status,
                                                                     cohort):
    """A refusal still decides; a CLI failure no longer hides a child's violation."""
    config = load(cohort)
    record = _l3_with_violating_child(tmp_path, config, root)
    assert record["status"] == status, record
    assert any(v.startswith("child audit-specialist: ") for v in record["trace_violations"]), (
        record["trace_violations"])
    assert launcher.canary_state(config, _l3_canary(config), [record]) == "CLOSED"


def test_a_child_violation_before_a_coordinator_timeout_is_an_invalid_trace(tmp_path):
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 20
    record = _l3_with_violating_child(tmp_path, config, {"sleep": 120})
    assert record["status"] == "INVALID_TRACE", record
    assert record["interrupted_as"] == "TIMEOUT"
    assert any(v.startswith("child audit-specialist: ") for v in record["trace_violations"])


@pytest.mark.parametrize("budget", ["30", "2"])
@pytest.mark.parametrize("status", ["REFUSAL", "TIMEOUT"])
def test_a_budget_breach_keeps_the_status_and_closes_the_canarys_arm(tmp_path, status, budget):
    """Over the limit (30 > 24) or unequal to the charged receipts (2 != 0)."""
    config = load(LADDER)
    block = _block(config)
    (tmp_path / "evidence_call_budget.txt").write_text(budget)
    record = launcher.post_session_rule({**_row(block[0], status), "trace_violations": []},
                                        tmp_path, max_calls=24)
    assert record["status"] == status
    assert record["budget_breaches"] and set(record["budget_breaches"]) <= set(
        record["trace_errors"])
    assert launcher.canary_state(config, block[0], [record]) == "CLOSED"
    clean = launcher.post_session_rule({**_row(block[0], status), "trace_violations": []},
                                       tmp_path / "absent", max_calls=24)
    assert "budget_breaches" not in clean
    assert launcher.canary_state(config, block[0], [clean]) == "OPEN"



# ---------------------------------------------------------------------------
# Third code review (#1357): a trace that cannot be read in full never opens an arm,
# and an interrupted record keeps its partial audit.
# ---------------------------------------------------------------------------

def _truncate_after_retention(monkeypatch, name: str = "native.jsonl") -> None:
    """Leave a half-written last line, as a kill can (#1348)."""
    real = launcher.retain_native

    def retain(work, session_id, config_dir):
        real(work, session_id, config_dir)
        with (work / name).open("a") as stream:
            stream.write('{"type": "assistant", "trunc')

    monkeypatch.setattr(launcher, "retain_native", retain)


def test_a_violation_beside_a_truncated_transcript_is_still_found(tmp_path, monkeypatch):
    """A fallback event in the stream, a truncated transcript, then the deadline."""
    _truncate_after_retention(monkeypatch)
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 3
    trial = first(config, "L0")
    record = run(tmp_path, config, trial, {"mutations": ["fallback_event"], "sleep": 60})
    assert record["status"] == "INVALID_TRACE", record
    assert record["interrupted_as"] == "TIMEOUT"
    assert "model_fallback event" in record["trace_violations"]
    assert record["trace_audited"] is False
    assert launcher.canary_state(config, trial, [record]) == "CLOSED"


def test_a_refusal_beside_a_truncated_transcript_keeps_its_violation(tmp_path, monkeypatch):
    _truncate_after_retention(monkeypatch)
    config = load(LADDER)
    trial = first(config, "L0")
    record = run(tmp_path, config, trial, {"mutations": ["refusal", "fallback_event"]})
    assert record["status"] == "REFUSAL", record
    assert "model_fallback event" in record["trace_violations"]
    assert launcher.canary_state(config, trial, [record]) == "CLOSED"


def test_a_timeout_whose_receipts_cannot_be_read_keeps_its_arm_closed(tmp_path, monkeypatch):
    _truncate_after_retention(monkeypatch, "server_tool_calls.jsonl")
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 3
    trial = first(config, "L2")
    record = run(tmp_path, config, trial, {"calls": [["list_evidence", {}]], "sleep": 60})
    assert record["status"] == "TIMEOUT", record
    assert record["trace_audited"] is False
    assert any("server_tool_calls.jsonl" in e for e in record["trace_errors"])
    assert launcher.canary_state(config, trial, [record]) == "CLOSED"


def test_a_truncated_transcript_does_not_fake_a_stream_only_message(tmp_path, monkeypatch):
    """A lost last record is not an abandoned response: no violation is invented."""
    real = launcher.retain_native

    def retain(work, session_id, config_dir):
        real(work, session_id, config_dir)
        lines = (work / "native.jsonl").read_text().splitlines(keepends=True)
        last = max(i for i, line in enumerate(lines) if '"type": "assistant"' in line)
        (work / "native.jsonl").write_text("".join(lines[:last]) + lines[last][:40])

    monkeypatch.setattr(launcher, "retain_native", retain)
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L1"), {})
    assert record["status"] == "INVALID_TRACE", record
    assert record["trace_violations"] == [], record["trace_violations"]
    assert record["trace_audited"] is False


def test_an_interrupted_record_keeps_its_partial_audit(tmp_path):
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 3
    trial = first(config, "L0")
    record = run(tmp_path, config, trial, {"sleep": 60})
    assert record["status"] == "TIMEOUT" and "interrupted_as" not in record, record
    assert record["interrupted_by"] == "deadline"
    assert record["trace_violations"] == [] and record["refusal_evidence"] == []
    assert isinstance(record["trace_errors"], list) and record["trace_audited"] is True
    assert launcher.canary_state(config, trial, [record]) == "OPEN"


def test_the_batch_summary_shows_what_the_stop_inspection_needs(tmp_path, capsys):
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 3
    code, _ = _batch(tmp_path, config, _block(config)[:1], {"sleep": 60})
    assert code == 2
    shown = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    for key in ("status", "trace_errors", "trace_violations", "budget_breaches",
                "trace_audited", "refusal_evidence", "interrupted_by", "interrupted_as",
                "child_statuses", "child_failures", "sequence_spend_usd", "uncosted_sessions"):
        assert key in shown, key
    assert shown["interrupted_by"] == "deadline"


def test_a_child_whose_record_write_was_cut_still_gives_up_its_refusal(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), {
        "root": {"calls": [delegate(r) for r in ROLES]},
        "child": {"calls": [["list_evidence", {}]]},
        "child_by_role": {"audit-specialist": {"mutations": ["refusal_stop_reason"]}},
    })
    assert record["status"] == "REFUSAL", record
    work = tmp_path / "root" / record["work_path"]
    child = work / "children" / "audit-specialist"
    (child / "record.json").write_text("")
    (child / "native.jsonl").unlink()
    launcher._retain_child_transcripts(work, tmp_path / "profile")
    assert (child / "native.jsonl").exists()
    out = launcher.certify(work, json.loads((work / "runtime.json").read_text()),
                           json.loads((work / "schema.json").read_text()),
                           launcher.load_policy(), role="L3",
                           session_id=record["session_id"], exit_code=record["exit_code"])
    assert out["status"] == "REFUSAL", out
    assert any(e.startswith("child audit-specialist: ") for e in out["refusal_evidence"])


def _plan_slot(config: dict, arm: str, replicate: int) -> dict:
    return next(t for t in launcher.sequenced_plan(config, "all")
                if t["arm"] == arm and t["phase"] == "ladder" and t["model_group"] == "primary"
                and t["replicate"] == replicate)


@pytest.mark.parametrize("scenario, status", [
    ({"mutations": ["refusal"]}, "REFUSAL"),
    ({"mutations": ["fallback_event"]}, "INVALID_TRACE"),
])
def test_validated_runs_refuses_an_attempt_after_its_slot_settled(tmp_path, scenario, status):
    """A selective retry the launcher never makes is refused wherever the register is read."""
    config = load(LADDER)
    trial = first(config, "L1")
    settled = run(tmp_path, config, trial, scenario)
    assert settled["status"] == status, settled
    again = run(tmp_path, config, trial, {})
    assert again["status"] == "VALID", again
    assert launcher.validated_runs(tmp_path / "root", config, [settled], COMMIT)
    with pytest.raises(ValueError, match="launcher refuses"):
        launcher.validated_runs(tmp_path / "root", config, [settled, again], COMMIT)


def test_validated_runs_refuses_an_attempt_of_an_arm_its_canary_closed(tmp_path):
    config = load(LADDER)
    closed = run(tmp_path, config, _plan_slot(config, "L1", 0), {"mutations": ["fallback_event"]})
    assert closed["status"] == "INVALID_TRACE"
    later = run(tmp_path, config, _plan_slot(config, "L1", 1), {})
    with pytest.raises(ValueError, match="canary"):
        launcher.validated_runs(tmp_path / "root", config, [closed, later], COMMIT)


def test_the_canary_rule_reads_the_slots_final_record_as_the_scorer_does():
    """[INVALID_TRACE, INVALID_OUTPUT] is never written, but it is never an open arm."""
    config = load(LADDER)
    block = _block(config)
    rows = [_row(block[0], "INVALID_TRACE"), _row(block[0], "INVALID_OUTPUT")]
    assert launcher.canary_state(config, block[0], rows) == "CLOSED"


def test_an_unreadable_budget_file_records_no_call_count(tmp_path):
    (tmp_path / "evidence_call_budget.txt").write_text("x")
    record = launcher.post_session_rule({"status": "TIMEOUT"}, tmp_path, max_calls=24)
    assert record["shared_evidence_calls"] is None and record["budget_breaches"]


def test_unreadable_child_receipts_are_a_budget_breach(tmp_path):
    child = tmp_path / "children" / ROLES[0]
    child.mkdir(parents=True)
    (child / "server_tool_calls.jsonl").write_text('{"tool": "list_evid')
    errors = launcher.receipt_budget_errors(tmp_path, 0)
    assert errors and "unreadable" in errors[0]
    record = launcher.post_session_rule({"status": "REFUSAL"}, tmp_path, max_calls=24)
    assert record["status"] == "REFUSAL" and record["budget_breaches"] == errors



# ---------------------------------------------------------------------------
# Owner decision 2026-10-10 ("$500 total (Recommended)"): one ceiling over the four
# sequence blocks, enforced by the launcher between trials.
# ---------------------------------------------------------------------------

def test_the_ceiling_is_the_owners_registered_value():
    cost = launcher.load_policy()["cost_control"]
    assert cost["sequence_ceiling_usd"] == 500
    assert cost["cohort_ceiling_checked"] == "between trials, never mid-trial"
    assert cost["per_session_usd_cap"] is None


def test_the_launcher_stops_before_a_trial_once_the_sequence_ceiling_is_reached(tmp_path,
                                                                                 capsys):
    config = load(LADDER)
    code, lines = _batch(tmp_path, config, _block(config)[:2], {"cost_usd": 600.0})
    assert code == 2
    assert [line["status"] for line in lines] == ["VALID"]  # the trial ran whole
    blocked = [line for line in capsys.readouterr().out.splitlines() if "BLOCKED" in line]
    assert len(blocked) == 1
    assert "spend ceiling" in blocked[0] and "600.00" in blocked[0]
    assert "(uncosted sessions: 0)" in blocked[0]


def test_a_trial_below_the_ceiling_runs(tmp_path):
    config = load(LADDER)
    code, lines = _batch(tmp_path, config, _block(config)[:2], {"cost_usd": 1.25})
    assert code == 0 and [line["status"] for line in lines] == ["VALID", "VALID"]


def test_sequence_spend_sums_root_and_child_result_costs(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), {
        "root": {"calls": [delegate(r) for r in ROLES], "cost_usd": 2.5},
        "child": {"calls": [["list_evidence", {}]], "cost_usd": 0.5},
    })
    assert record["status"] == "VALID", record
    spent, uncosted = launcher.sequence_spend(config, [record], root=tmp_path / "root")
    assert spent == pytest.approx(4.0) and uncosted == 0
    # A session killed before its result event reports no cost; it is counted apart.
    stream = tmp_path / "root" / record["work_path"] / "children" / ROLES[0] / "stream.jsonl"
    stream.write_text("".join(line + "\n" for line in stream.read_text().splitlines()[:-1]))
    spent, uncosted = launcher.sequence_spend(config, [record], root=tmp_path / "root")
    assert spent == pytest.approx(3.5) and uncosted == 1


def test_sequence_spend_reads_every_sequence_cohorts_register(tmp_path):
    units, opus = load(LADDER), load(FAULT_OPUS)
    ladder = run(tmp_path, units, first(units, "L1"), {"cost_usd": 3.0})
    fault = run(tmp_path, opus, launcher.sequenced_plan(opus, "all")[0],
                {"cost_usd": 0.75, "answer": FAULT_ANSWER})
    register = tmp_path / "root" / opus["paths"]["results"] / "run_register.jsonl"
    register.write_text(json.dumps(fault, sort_keys=True) + "\n")
    spent, _ = launcher.sequence_spend(units, [ladder], root=tmp_path / "root")
    assert spent == pytest.approx(3.75)


# ---------------------------------------------------------------------------
# Fourth review (#1361): what an L3 canary's children decide, and the fail-closed rules.
# ---------------------------------------------------------------------------

BAD_CHILD_ANSWER = {"answer": {"report": 1}}  # the child's StructuredOutput fails its schema


def _l3_root(root: dict, child_by_role: dict | None = None) -> dict:
    return {"root": {"calls": [delegate(r) for r in ROLES], **root},
            "child": {"calls": [["list_evidence", {}]]},
            "child_by_role": child_by_role or {}}


def _recertify(work: Path, record: dict) -> dict:
    return launcher.certify(work, json.loads((work / "runtime.json").read_text()),
                            json.loads((work / "schema.json").read_text()),
                            launcher.load_policy(), role=record["arm"],
                            session_id=record["session_id"], exit_code=record["exit_code"])


@pytest.mark.parametrize("role, root, status, state", [
    (ROLES[0], {}, "INVALID_TRACE", "CLOSED"),
    (ROLES[2], {}, "INVALID_TRACE", "CLOSED"),
    (ROLES[0], {"mutations": ["refusal"]}, "REFUSAL", "OPEN"),
    (ROLES[2], {"mutations": ["refusal"]}, "REFUSAL", "OPEN"),
    (ROLES[0], {"exit_code": 1}, "MODEL_ERROR", "CLOSED"),
])
def test_the_coordinators_own_outcome_decides_after_a_child_failed_its_schema(
    tmp_path, role, root, status, state
):
    """A child's schema failure is a model outcome, never a harness violation (#1361)."""
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"),
                 _l3_root(root, {role: BAD_CHILD_ANSWER}))
    child = tmp_path / "root" / record["work_path"] / "children" / role / "record.json"
    assert json.loads(child.read_text())["status"] == "INVALID_OUTPUT"
    assert record["status"] == status, record
    assert record["trace_violations"] == []
    assert launcher.canary_state(config, first(config, "L3"), [record]) == state


def test_a_coordinator_timeout_after_a_child_failed_its_schema_opens_the_arm(tmp_path):
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 20
    record = run(tmp_path, config, first(config, "L3"),
                 _l3_root({"sleep": 120}, {ROLES[0]: BAD_CHILD_ANSWER}))
    assert record["status"] == "TIMEOUT", record
    assert record["trace_violations"] == [] and record["trace_audited"] is True
    assert launcher.canary_state(config, first(config, "L3"), [record]) == "OPEN"


def test_a_child_whose_treatment_differs_is_a_violation(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), _l3_root({"mutations": ["refusal"]}))
    assert record["status"] == "REFUSAL"
    assert launcher.canary_state(config, first(config, "L3"), [record]) == "OPEN"
    work = tmp_path / "root" / record["work_path"]
    path = work / "children" / ROLES[1] / "runtime.json"
    runtime = json.loads(path.read_text())
    assert "max_calls" in runtime
    path.write_text(json.dumps({**runtime, "max_calls": runtime["max_calls"] + 1}))
    out = _recertify(work, record)
    assert out["status"] == "REFUSAL"
    assert f"child {ROLES[1]}: treatment differs from its coordinator" in out["trace_violations"]
    assert launcher.canary_state(config, first(config, "L3"), [{**record, **out}]) == "CLOSED"


def test_nested_delegation_and_shared_child_sessions_are_violations(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), _l3_root({"mutations": ["refusal"]}))
    work = tmp_path / "root" / record["work_path"]
    (work / "children" / ROLES[0] / "children" / "invented").mkdir(parents=True)
    out = _recertify(work, record)
    assert f"child {ROLES[0]}: nested delegation is unregistered" in out["trace_violations"]
    (work / "children" / ROLES[0] / "children" / "invented").rmdir()
    (work / "children" / ROLES[0] / "children").rmdir()
    path = work / "children" / ROLES[1] / "record.json"
    other = json.loads((work / "children" / ROLES[2] / "record.json").read_text())
    path.write_text(json.dumps({**json.loads(path.read_text()),
                                "session_id": other["session_id"]}))
    out = _recertify(work, record)
    assert "child native identities are not three distinct sessions" in out["trace_violations"]


def test_a_canary_whose_cleanup_left_processes_closes_its_arm():
    config = load(LADDER)
    block = _block(config)
    row = {**_row(block[0], "TIMEOUT"), "cleanup_error": {"invented": "processes survived"}}
    assert launcher.canary_state(config, block[0], [row]) == "CLOSED"


def _cut_at_launch(child: Path, profile: Path) -> None:
    """The state a deadline kill leaves when it cuts a child before its CLI wrote anything."""
    started = json.loads((child / "record.json").read_text())
    for name in ("native.jsonl", "answer.json", "model_calls.jsonl", "server_tool_calls.jsonl"):
        (child / name).unlink(missing_ok=True)
    (child / "stream.jsonl").write_text("")
    (child / "record.json").write_text(json.dumps(
        {**{k: started[k] for k in ("started_at", "model", "session_id", "prompt_sha256")},
         "status": "STARTED"}))
    for transcript in (profile / "projects").glob(f"*/{started['session_id']}.jsonl"):
        transcript.unlink()


def test_a_child_the_deadline_cut_at_launch_leaves_nothing_unaudited(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), _l3_root({}))
    assert record["status"] == "VALID", record
    work = tmp_path / "root" / record["work_path"]
    _cut_at_launch(work / "children" / ROLES[2], tmp_path / "profile")
    out = launcher.classify_interrupted(
        work, json.loads((work / "runtime.json").read_text()),
        json.loads((work / "schema.json").read_text()), launcher.load_policy(),
        role="L3", session_id=record["session_id"], interrupted="deadline")
    assert out["status"] == "TIMEOUT" and out["trace_audited"] is True, out
    row = {**_row(first(config, "L3"), "TIMEOUT"), **out}
    assert launcher.canary_state(config, first(config, "L3"), [row]) == "OPEN"


def test_registered_session_ids_survive_a_cut_child_record(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), _l3_root({}))
    register = tmp_path / "root" / config["paths"]["results"] / "run_register.jsonl"
    register.write_text(json.dumps(record) + "\n")
    before = launcher.registered_session_ids(config, root=tmp_path / "root")
    assert len(before) == 4
    child = tmp_path / "root" / record["work_path"] / "children" / ROLES[2] / "record.json"
    child.write_text("")
    assert launcher.registered_session_ids(config, root=tmp_path / "root") == before


def test_a_refusal_with_a_truncated_transcript_and_no_violation_closes_its_arm(tmp_path,
                                                                                monkeypatch):
    _truncate_after_retention(monkeypatch)
    config = load(LADDER)
    trial = first(config, "L1")
    record = run(tmp_path, config, trial, {"mutations": ["refusal"]})
    assert record["status"] == "REFUSAL", record
    assert record["trace_violations"] == [] and "budget_breaches" not in record
    assert record["trace_audited"] is False
    assert launcher.canary_state(config, trial, [record]) == "CLOSED"


def test_a_timeout_with_a_truncated_transcript_and_no_violation_closes_its_arm(tmp_path,
                                                                                monkeypatch):
    _truncate_after_retention(monkeypatch)
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 3
    trial = first(config, "L0")
    record = run(tmp_path, config, trial, {"sleep": 60})
    assert record["status"] == "TIMEOUT", record
    assert record["trace_violations"] == [] and "budget_breaches" not in record
    assert record["trace_audited"] is False
    assert launcher.canary_state(config, trial, [record]) == "CLOSED"


def test_a_refusing_l3_canary_whose_child_transcript_lost_a_line_closes_its_arm(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), _l3_root({"mutations": ["refusal"]}))
    work = tmp_path / "root" / record["work_path"]
    with (work / "children" / ROLES[1] / "native.jsonl").open("a") as stream:
        stream.write('{"type": "assistant", "trunc')
    out = _recertify(work, record)
    assert out["status"] == "REFUSAL" and out["trace_violations"] == []
    assert out["trace_audited"] is False
    assert launcher.canary_state(config, first(config, "L3"), [{**record, **out}]) == "CLOSED"



# ---------------------------------------------------------------------------
# Fifth review (#1362): missing child ids, profile-only transcripts, child harness
# failures and the ceiling's measure.
# ---------------------------------------------------------------------------

def _drop_profile_copy(profile: Path, session: str) -> None:
    for transcript in (profile / "projects").glob(f"*/{session}.jsonl"):
        transcript.unlink()


def _empty_role_dir(child: Path, profile: Path) -> None:
    """The role directory the server creates before its deadline check, left empty."""
    session = json.loads((child / "record.json").read_text())["session_id"]
    shutil.rmtree(child)
    child.mkdir()
    _drop_profile_copy(profile, session)


def _cut_before_record(child: Path, profile: Path) -> None:
    """Killed inside run_model after runtime.json, before command.json and record.json."""
    session = json.loads((child / "record.json").read_text())["session_id"]
    for path in list(child.iterdir()):
        if path.name not in {"cwd", "input.txt", "system.txt", "schema.json", "runtime.json"}:
            shutil.rmtree(path) if path.is_dir() else path.unlink()
    _drop_profile_copy(profile, session)


@pytest.mark.parametrize("cut", [_empty_role_dir, _cut_before_record])
def test_a_child_with_no_retained_session_id_is_not_a_violation(tmp_path, cut):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), _l3_root({}))
    assert record["status"] == "VALID", record
    work = tmp_path / "root" / record["work_path"]
    cut(work / "children" / ROLES[2], tmp_path / "profile")
    out = launcher.classify_interrupted(
        work, json.loads((work / "runtime.json").read_text()),
        json.loads((work / "schema.json").read_text()), launcher.load_policy(),
        role="L3", session_id=record["session_id"], interrupted="deadline")
    assert out["status"] == "TIMEOUT" and out["trace_violations"] == [], out
    assert out["trace_audited"] is True and out["child_failures"] == []
    assert out["child_statuses"][ROLES[2]] == "NO_RECORD"
    row = {**_row(first(config, "L3"), "TIMEOUT"), **out}
    assert launcher.canary_state(config, first(config, "L3"), [row]) == "OPEN"


def test_a_child_whose_transcript_is_only_in_the_profile_left_a_trace(tmp_path):
    """Killed at launch on the finished path, its transcript (a violation) still retained."""
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"),
                 _l3_root({"mutations": ["refusal"]}, {ROLES[2]: {"mutations": ["wrong_model"]}}))
    work = tmp_path / "root" / record["work_path"]
    child = work / "children" / ROLES[2]
    started = json.loads((child / "record.json").read_text())
    for name in ("native.jsonl", "answer.json", "model_calls.jsonl", "server_tool_calls.jsonl"):
        (child / name).unlink(missing_ok=True)
    (child / "stream.jsonl").write_text("")
    (child / "record.json").write_text(json.dumps(
        {**{k: started[k] for k in ("started_at", "model", "session_id", "prompt_sha256")},
         "status": "STARTED"}))
    assert list((tmp_path / "profile" / "projects").glob(f"*/{started['session_id']}.jsonl"))
    out = _recertify(work, record)
    assert out["status"] == "REFUSAL" and out["trace_audited"] is False, out
    assert launcher.canary_state(config, first(config, "L3"), [{**record, **out}]) == "CLOSED"


def test_a_finished_coordinator_retains_its_childrens_transcripts_first(tmp_path, monkeypatch):
    calls = []
    real = launcher._retain_child_transcripts

    def retain(work, config_dir):
        calls.append(work)
        real(work, config_dir)

    monkeypatch.setattr(launcher, "_retain_child_transcripts", retain)
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), _l3_root({}))
    assert record["status"] == "VALID", record
    assert calls == [tmp_path / "root" / record["work_path"]]


def test_a_child_whose_transcript_was_never_written_keeps_the_trace_unaudited(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"),
                 _l3_root({"mutations": ["refusal"]}, {ROLES[0]: {"transcript_copies": 0}}))
    assert record["status"] == "REFUSAL", record
    assert record["trace_audited"] is False
    assert launcher.canary_state(config, first(config, "L3"), [record]) == "CLOSED"


def test_a_child_with_a_lost_transcript_line_and_an_empty_stream_is_unaudited(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), _l3_root({"mutations": ["refusal"]}))
    work = tmp_path / "root" / record["work_path"]
    child = work / "children" / ROLES[1]
    with (child / "native.jsonl").open("a") as stream:
        stream.write('{"type": "assistant", "trunc')
    (child / "stream.jsonl").write_text("")
    _drop_profile_copy(tmp_path / "profile",
                       json.loads((child / "record.json").read_text())["session_id"])
    out = _recertify(work, record)
    assert out["trace_audited"] is False
    assert launcher.canary_state(config, first(config, "L3"), [{**record, **out}]) == "CLOSED"


@pytest.mark.parametrize("child, status", [
    ({"exit_code": 1}, "MODEL_ERROR"),
    ({"mutations": ["duplicate_request_id"]}, "INVALID_TRACE"),
])
def test_a_child_that_completed_with_a_harness_failure_closes_its_arm(tmp_path, child, status):
    """INVALID_TRACE and MODEL_ERROR are harness failures in any session of the canary."""
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"),
                 _l3_root({"mutations": ["refusal"]}, {ROLES[0]: child}))
    assert record["status"] == "REFUSAL", record
    assert record["trace_violations"] == []
    assert record["child_statuses"][ROLES[0]] == status
    assert record["child_failures"] == [f"child {ROLES[0]}: {status}"]
    assert launcher.canary_state(config, first(config, "L3"), [record]) == "CLOSED"


def test_child_statuses_are_recorded_and_a_childs_schema_failure_is_no_harness_failure(
    tmp_path,
):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"),
                 _l3_root({"mutations": ["refusal"]}, {ROLES[0]: BAD_CHILD_ANSWER}))
    # The host refused the audit role after the failed evidence child, so it never ran.
    assert record["child_statuses"] == {ROLES[0]: "INVALID_OUTPUT", ROLES[1]: "VALID"}
    assert record["child_failures"] == []
    assert launcher.canary_state(config, first(config, "L3"), [record]) == "OPEN"


def test_the_ceiling_blocks_at_exactly_its_value(tmp_path, capsys):
    config = load(LADDER)
    code, lines = _batch(tmp_path, config, _block(config)[:2], {"cost_usd": 500.0})
    assert code == 2 and len(lines) == 1
    assert "spend ceiling" in capsys.readouterr().out


@pytest.mark.parametrize("costs, expected", [
    ([1.0, 2.5], 2.5),
    ([2.5, 1.0], 2.5),
    ([10 ** 400], None),
    ([2.5, None], 2.5),
    ([float("nan")], None),
    ([float("inf")], None),
    ([-5.0], None),
    ([], None),
])
def test_a_sessions_cost_is_its_largest_finite_reported_cost(tmp_path, costs, expected):
    work = tmp_path / "w"
    work.mkdir()
    (work / "stream.jsonl").write_text("".join(
        json.dumps({"type": "result", "total_cost_usd": cost}) + "\n" for cost in costs))
    assert launcher._session_cost(work) == expected


def test_only_prepared_child_sessions_count_as_uncosted(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"),
                 _l3_root({"cost_usd": 1.0}, None))
    work = tmp_path / "root" / record["work_path"]
    _empty_role_dir(work / "children" / ROLES[2], tmp_path / "profile")
    spent, uncosted = launcher.sequence_spend(config, [record], root=tmp_path / "root")
    assert uncosted == 2  # the two remaining children report no cost; the empty dir is no session
    assert spent == pytest.approx(1.0)


def test_session_costs_are_read_once_per_unchanged_stream(tmp_path, monkeypatch):
    work = tmp_path / "w"
    work.mkdir()
    (work / "stream.jsonl").write_text(json.dumps({"type": "result", "total_cost_usd": 1.5}) + "\n")
    reads = []
    real = launcher.read_jsonl_partial

    def counting(path):
        reads.append(path)
        return real(path)

    monkeypatch.setattr(launcher, "read_jsonl_partial", counting)
    assert launcher._session_cost(work) == launcher._session_cost(work) == 1.5
    assert len(reads) == 1



# ---------------------------------------------------------------------------
# Sixth review (#1363): which child outcomes count, transcript retention order, the
# measure's edge cases and macOS process-group cleanup.
# ---------------------------------------------------------------------------

def _interrupt(work: Path, record: dict) -> dict:
    return launcher.classify_interrupted(
        work, json.loads((work / "runtime.json").read_text()),
        json.loads((work / "schema.json").read_text()), launcher.load_policy(),
        role="L3", session_id=record["session_id"], interrupted="deadline")


def test_a_child_that_recorded_its_own_timeout_is_no_harness_failure(tmp_path):
    """The child's run_model wrote TIMEOUT at the shared deadline before the root's kill."""
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), _l3_root({}))
    work = tmp_path / "root" / record["work_path"]
    child = work / "children" / ROLES[2]
    own = json.loads((child / "record.json").read_text())
    timed_out = launcher.classify_interrupted(
        child, json.loads((child / "runtime.json").read_text()),
        json.loads((child / "schema.json").read_text()), launcher.load_policy(),
        role="L3_child", session_id=own["session_id"], interrupted="deadline", child=True)
    assert timed_out["status"] == "TIMEOUT", timed_out
    own = {k: v for k, v in own.items() if k != "exit_code"}
    (child / "record.json").write_text(json.dumps(
        {**own, "interrupted_by": "deadline", **timed_out}))
    out = _interrupt(work, record)
    assert out["status"] == "TIMEOUT" and out["child_failures"] == [], out
    assert out["child_statuses"][ROLES[2]] == "TIMEOUT"
    row = {**_row(first(config, "L3"), "TIMEOUT"), **out}
    assert launcher.canary_state(config, first(config, "L3"), [row]) == "OPEN"


def test_a_child_killed_mid_run_with_its_coordinator_is_not_counted(tmp_path):
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), _l3_root({}))
    work = tmp_path / "root" / record["work_path"]
    path = work / "children" / ROLES[2] / "record.json"
    own = json.loads(path.read_text())
    path.write_text(json.dumps(
        {**{k: own[k] for k in ("started_at", "model", "session_id", "prompt_sha256")},
         "status": "STARTED"}))
    out = _interrupt(work, record)
    assert out["child_statuses"][ROLES[2]] == "STARTED" and out["child_failures"] == []
    row = {**_row(first(config, "L3"), "TIMEOUT"), **out}
    assert launcher.canary_state(config, first(config, "L3"), [row]) == "OPEN"


def test_a_finished_child_that_no_longer_certifies_is_a_harness_failure(tmp_path):
    """Its own record says VALID; its retained trace now re-certifies INVALID_TRACE."""
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), _l3_root({"mutations": ["refusal"]}))
    work = tmp_path / "root" / record["work_path"]
    stream = work / "children" / ROLES[1] / "stream.jsonl"
    lines = stream.read_text().splitlines(keepends=True)
    stream.write_text("".join(lines) + lines[-1])  # a repeated result event, an error only
    out = _recertify(work, record)
    assert out["status"] == "REFUSAL" and out["trace_violations"] == []
    assert out["child_failures"] == [f"child {ROLES[1]}: INVALID_TRACE"], out
    assert launcher.canary_state(config, first(config, "L3"), [{**record, **out}]) == "CLOSED"


def test_a_finished_coordinator_retains_child_transcripts_before_certifying(tmp_path,
                                                                            monkeypatch):
    order = []
    retain, certify = launcher._retain_child_transcripts, launcher.certify

    def retaining(work, config_dir):
        order.append("retain")
        retain(work, config_dir)

    def certifying(*args, **kwargs):
        order.append("certify")
        return certify(*args, **kwargs)

    monkeypatch.setattr(launcher, "_retain_child_transcripts", retaining)
    monkeypatch.setattr(launcher, "certify", certifying)
    config = load(LADDER)
    run(tmp_path, config, first(config, "L3"), _l3_root({}))
    assert order[:2] == ["retain", "certify"], order


def test_a_zombie_only_process_group_is_still_a_timeout(tmp_path, monkeypatch):
    """macOS refuses killpg (EPERM) for a group of zombies; the session is verified anyway."""
    import codex_process_cleanup

    def refuse(session_id):
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(codex_process_cleanup, "terminate_owned_session", refuse)
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 3
    record = run(tmp_path, config, first(config, "L0"), {"sleep": 60})
    assert record["status"] == "TIMEOUT", record
    assert record["interrupted_by"] == "deadline" and "cleanup_error" not in record



# ---------------------------------------------------------------------------
# claude-fable-5-1 pre-tag probes (#1364): the model-specific tool-batching reminder.
# ---------------------------------------------------------------------------

def test_the_registered_environment_switches_off_the_injected_reminders():
    """The binary reads 0 as no reminder; an empty value counts as unset (live probe)."""
    env = launcher.load_policy()["environment"]["set"]
    assert env["CLAUDE_CODE_TOASTY_THIMBLE"] == "0" and env["CLAUDE_CODE_GENTLE_PARASOL"] == "0"
    # The silent-turn reminder is on by default for both registered models (#1366).
    assert env["CLAUDE_CODE_SILENT_TURN_REMINDER"] == "0"
    assert env["CLAUDE_CODE_MODEL_CAPABILITIES"] == "-elapsed_time_reminder"


@pytest.mark.parametrize("unswitched", [None, ""])
def test_a_fable_tool_session_carries_no_batching_reminder(tmp_path, monkeypatch, unswitched):
    units = load(LADDER)
    trial = first(units, "L2", group="secondary")
    record = run(tmp_path / "registered", units, trial, {"calls": [["list_evidence", {}]]})
    assert record["status"] == "VALID", record.get("trace_errors")
    # Without the registered switch, or with an empty value (which the binary reads as
    # unset), the reminder would be an unregistered attachment.
    policy = copy.deepcopy(launcher.load_policy())
    if unswitched is None:
        del policy["environment"]["set"]["CLAUDE_CODE_TOASTY_THIMBLE"]
    else:
        policy["environment"]["set"]["CLAUDE_CODE_TOASTY_THIMBLE"] = unswitched
    real = launcher.load_policy
    monkeypatch.setattr(launcher, "load_policy",
                        lambda path=None: policy if path is not None else real())
    monkeypatch.setattr(launcher, "digest", lambda path: "unchecked")
    unswitched = run(tmp_path / "unswitched", units, trial, {"calls": [["list_evidence", {}]]})
    assert unswitched["status"] == "INVALID_TRACE"
    assert "unregistered attachment type: batching_reminder_sent" in unswitched[
        "trace_violations"]



# ---------------------------------------------------------------------------
# Seventh review (#1365): the own-record branch, EPERM at cleanup, atomic transcript
# copies and a child whose record is unreadable.
# ---------------------------------------------------------------------------

def test_a_child_cut_off_by_a_launcher_error_after_usage_closes_its_arm(tmp_path):
    """Its own record is MODEL_ERROR with no exit code: the own record decides."""
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), _l3_root({"mutations": ["refusal"]}))
    work = tmp_path / "root" / record["work_path"]
    child = work / "children" / ROLES[1]
    own = json.loads((child / "record.json").read_text())
    cut = launcher.classify_interrupted(
        child, json.loads((child / "runtime.json").read_text()),
        json.loads((child / "schema.json").read_text()), launcher.load_policy(),
        role="L3_child", session_id=own["session_id"], interrupted="os_error", child=True)
    assert cut["status"] == "MODEL_ERROR", cut
    own = {k: v for k, v in own.items() if k != "exit_code"}
    (child / "record.json").write_text(json.dumps({**own, "interrupted_by": "os_error", **cut}))
    out = _recertify(work, record)
    assert out["status"] == "REFUSAL"
    assert out["child_failures"] == [f"child {ROLES[1]}: MODEL_ERROR"], out
    assert launcher.canary_state(config, first(config, "L3"), [{**record, **out}]) == "CLOSED"


def test_a_child_with_an_unreadable_record_and_a_profile_transcript_is_unaudited(tmp_path):
    """The session id for the profile lookup comes from command.json (#1365 n10)."""
    config = load(LADDER)
    record = run(tmp_path, config, first(config, "L3"), _l3_root({"mutations": ["refusal"]}))
    work = tmp_path / "root" / record["work_path"]
    child = work / "children" / ROLES[2]
    (child / "record.json").write_text("")
    (child / "native.jsonl").unlink()
    (child / "stream.jsonl").write_text("")
    out = _recertify(work, record)
    assert out["child_statuses"][ROLES[2]] == "NO_RECORD"
    assert out["trace_audited"] is False
    assert launcher.canary_state(config, first(config, "L3"), [{**record, **out}]) == "CLOSED"


def _zombie_leader_with_a_live_member() -> tuple[subprocess.Popen, int]:
    """A session whose leader exited (a zombie group on macOS) and a live member."""
    leader = subprocess.Popen(["sh", "-c", "set -m; sleep 60 & echo $!; exit 0"],
                              stdout=subprocess.PIPE, text=True, start_new_session=True)
    assert leader.stdout is not None
    try:
        member = int(leader.stdout.readline())
    except ValueError:
        try:
            os.killpg(leader.pid, signal.SIGKILL)
        except OSError:
            pass
        leader.wait()
        raise
    leader.stdout.close()
    deadline = time.time() + 5
    while time.time() < deadline:  # wait for the leader to exit, without reaping it
        state = subprocess.run(["ps", "-o", "stat=", "-p", str(leader.pid)],
                               capture_output=True, text=True).stdout.strip()
        if not state or state.startswith("Z"):
            break
        time.sleep(0.02)
    return leader, member


def _gone(pid: int, within: float = 5.0) -> bool:
    deadline = time.time() + within
    while time.time() < deadline:
        state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)],
                               capture_output=True, text=True).stdout.strip()
        if not state or state.startswith("Z"):
            return True
        time.sleep(0.02)
    return False


@pytest.mark.parametrize("forced", [False, True])
def test_terminate_session_kills_a_live_member_behind_a_zombie_leader(monkeypatch, forced):
    """Real EPERM on macOS; ``forced`` makes the shared cleanup raise it on every platform."""
    import codex_process_cleanup
    import claude_runtime

    if forced:
        def refuse(session_id):
            raise PermissionError(1, "Operation not permitted")

        monkeypatch.setattr(codex_process_cleanup, "terminate_owned_session", refuse)
    raised = []
    if not forced:
        shared = codex_process_cleanup.terminate_owned_session

        def recording(session_id):
            try:
                shared(session_id)
            except PermissionError:
                raised.append(session_id)
                raise

        monkeypatch.setattr(codex_process_cleanup, "terminate_owned_session", recording)
    leader, member = _zombie_leader_with_a_live_member()
    try:
        started = time.time()
        claude_runtime.terminate_session(leader.pid)
        assert time.time() - started < 6
        assert _gone(member), "a live member of the owned session survived"
        if not forced and sys.platform == "darwin":
            assert raised == [leader.pid], "macOS should refuse killpg for a zombie group"
    finally:
        try:
            os.kill(member, signal.SIGKILL)
        except ProcessLookupError:
            pass
        leader.wait()


@pytest.mark.parametrize("failure", ["snapshot", "survivor"])
def test_terminate_session_reports_what_it_cannot_clean(monkeypatch, failure):
    import codex_process_cleanup
    import claude_runtime

    def refuse(session_id):
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(codex_process_cleanup, "terminate_owned_session", refuse)
    leader, member = _zombie_leader_with_a_live_member()
    try:
        if failure == "snapshot":
            def blind():
                raise OSError("invented: ps unavailable")

            monkeypatch.setattr(codex_process_cleanup, "process_snapshot", blind)
        else:
            monkeypatch.setattr(claude_runtime.os, "kill", lambda pid, sig: None)
        with pytest.raises(codex_process_cleanup.SessionCleanupError):
            claude_runtime.terminate_session(leader.pid)
    finally:
        monkeypatch.undo()  # os.kill itself may be the patched function
        try:
            os.kill(member, signal.SIGKILL)
        except ProcessLookupError:
            pass
        leader.wait()


def test_a_finished_session_whose_group_is_only_zombies_stays_valid(tmp_path, monkeypatch):
    """The cleanup after a normal exit (the finally call site) tolerates EPERM too."""
    import codex_process_cleanup

    def refuse(session_id):
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(codex_process_cleanup, "terminate_owned_session", refuse)
    config = load(LADDER)
    started = time.time()
    record = run(tmp_path, config, first(config, "L0"), {})
    assert record["status"] == "VALID", record
    assert time.time() - started < 30


def test_a_zombie_only_group_at_the_deadline_is_a_prompt_timeout(tmp_path, monkeypatch):
    import codex_process_cleanup

    def refuse(session_id):
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(codex_process_cleanup, "terminate_owned_session", refuse)
    config = load(LADDER)
    config["execution"]["timeout_seconds"] = 3
    started = time.time()
    record = run(tmp_path, config, first(config, "L0"), {"sleep": 60})
    assert record["status"] == "TIMEOUT" and "cleanup_error" not in record, record
    assert time.time() - started < 30, "the fallback waited out the session instead of killing it"


def test_a_transcript_copy_cut_short_leaves_no_partial_native_transcript(tmp_path, monkeypatch):
    import claude_runtime

    source = tmp_path / "profile" / "projects" / "p"
    source.mkdir(parents=True)
    session = "11111111-1111-4111-8111-111111111111"
    (source / f"{session}.jsonl").write_text('{"type": "user"}\n' * 50)
    work = tmp_path / "work"
    work.mkdir()

    def cut(src, dst, *args, **kwargs):
        assert Path(dst).name != "native.jsonl", "the copy must not write the final name"
        Path(dst).write_text('{"type": "user"}\n' * 3)
        raise OSError("invented: killed mid-copy")

    monkeypatch.setattr(claude_runtime.shutil, "copyfile", cut)
    with pytest.raises(OSError):
        claude_runtime.retain_native(work, session, tmp_path / "profile")
    assert not (work / "native.jsonl").exists()
    assert list(work.iterdir()) == [], "the partial copy must be removed"
    monkeypatch.undo()
    claude_runtime.retain_native(work, session, tmp_path / "profile")
    assert (work / "native.jsonl").read_text() == '{"type": "user"}\n' * 50



# ---------------------------------------------------------------------------
# Final review (#1366): the silent-turn reminder of both registered models.
# ---------------------------------------------------------------------------

SIX_CALLS = {"calls": [["list_evidence", {}]] * 6}


@pytest.mark.parametrize("group", ["primary", "secondary"])
def test_six_text_free_tool_turns_carry_no_silent_turn_reminder(tmp_path, monkeypatch, group):
    units = load(LADDER)
    trial = first(units, "L2", group=group)
    record = run(tmp_path / "registered", units, trial, SIX_CALLS)
    assert record["status"] == "VALID", record.get("trace_errors")
    policy = copy.deepcopy(launcher.load_policy())
    del policy["environment"]["set"]["CLAUDE_CODE_SILENT_TURN_REMINDER"]
    real = launcher.load_policy
    monkeypatch.setattr(launcher, "load_policy",
                        lambda path=None: policy if path is not None else real())
    monkeypatch.setattr(launcher, "digest", lambda path: "unchecked")
    unswitched = run(tmp_path / "unswitched", units, trial, SIX_CALLS)
    assert unswitched["status"] == "INVALID_TRACE"
    assert "unregistered attachment type: silent_turn_reminder" in unswitched["trace_violations"]


# ---------------------------------------------------------------------------
# Zero-cost error result accounting (#1370).
# ---------------------------------------------------------------------------


def test_zero_cost_error_result_with_model_usage_is_uncosted(tmp_path):
    """A result event with is_error=True and total_cost_usd=0 after model calls is uncosted (#1370)."""
    used_dir = tmp_path / "used_error"
    used_dir.mkdir()
    (used_dir / "stream.jsonl").write_text(
        json.dumps(
            {
                "type": "assistant",
                "message": {
                    "model": "claude-opus-4-7",
                    "usage": {"input_tokens": 120, "output_tokens": 35},
                },
            }
        )
        + "\n"
        + json.dumps(
            {
                "type": "result",
                "subtype": "error_max_structured_output_retries",
                "is_error": True,
                "num_turns": 6,
                "total_cost_usd": 0,
                "modelUsage": {},
            }
        )
        + "\n"
    )
    assert launcher._session_cost(used_dir) is None

    # A session that errored before any model call or turn remains 0.0 cost.
    unused_dir = tmp_path / "unused_error"
    unused_dir.mkdir()
    (unused_dir / "stream.jsonl").write_text(
        json.dumps(
            {
                "type": "result",
                "subtype": "error_during_execution",
                "is_error": True,
                "num_turns": 0,
                "total_cost_usd": 0,
                "modelUsage": {},
            }
        )
        + "\n"
    )
    assert launcher._session_cost(unused_dir) == 0.0

