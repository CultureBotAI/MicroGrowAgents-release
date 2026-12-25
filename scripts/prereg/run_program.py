"""Launch isolated, instrumented prospective experiments only after preregistration.

The default is a plan. --run explicitly consumes the configured Claude account's
quota. Service failures are recorded and stop the batch; they are never counted as
experimental responses or replaced with locally authored decisions.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import shlex
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts/provenance"))
from microgrowagents.analysis.agentic_evidence import digest, verify_bundle
from microgrowagents.analysis.agentic_evaluation import (
    extract_historical_decisions,
    validate_proposal,
)
from trace_session import deposit, read_transcript
from l3_audit import audit_l3_completion

CONFIG = ROOT / "provenance/prereg/agentic_prereg_v1.yaml"


def check_frozen_protocol(root: Path, inventory: Path, tag: str) -> str:
    """Require the tag and byte-identical protocol/code/evidence before a model call."""
    result = subprocess.run(
        ["git", "-C", str(root), "rev-parse", f"{tag}^{{commit}}"], capture_output=True, text=True
    )
    if result.returncode:
        raise ValueError(f"required preregistration tag is absent: {tag}")
    commit = result.stdout.strip()
    name = inventory.relative_to(root).as_posix()
    frozen = subprocess.run(
        ["git", "-C", str(root), "show", f"{commit}:{name}"], capture_output=True
    )
    if frozen.returncode or frozen.stdout != inventory.read_bytes():
        raise ValueError("protocol inventory drift from the preregistration tag")
    for row in json.loads(frozen.stdout)["files"]:
        path = root / row["path"]
        if (
            not path.resolve().is_relative_to(root.resolve())
            or not path.is_file()
            or digest(path) != row["sha256"]
        ):
            raise ValueError(f"protocol drift: {row['path']}")
        tagged = subprocess.run(
            ["git", "-C", str(root), "show", f"{commit}:{row['path']}"], capture_output=True
        )
        if tagged.returncode or hashlib.sha256(tagged.stdout).hexdigest() != row["sha256"]:
            raise ValueError(f"protocol member was not frozen by the tag: {row['path']}")
    return commit


def classify_result(result: dict[str, Any]) -> str:
    """Distinguish actual model completion from service, quota, and budget failures."""
    subtype = result.get("subtype", "")
    if "max_budget" in subtype:
        return "BUDGET_EXHAUSTED"
    if result.get("is_error"):
        return "BLOCKED_SERVICE" if not result.get("modelUsage") else "MODEL_ERROR"
    return "COMPLETED" if subtype == "success" else "MODEL_ERROR"


def make_command(
    config: dict[str, Any], work: Path, arm: str, model_group: str, session_id: str
) -> list[str]:
    """Build a CLI invocation with no implicit settings, general filesystem tools, or resume."""
    command = [
        "claude",
        "-p",
        "--restricted",
        "--setting-sources",
        "",
        "--strict-mcp-config",
        "--mcp-config",
        str(work / "mcp.json"),
        "--settings",
        str(work / "settings.json"),
        "--disable-slash-commands",
        "--tools",
        "Agent" if arm == "L3" else "",
        "--allowed-tools",
        "mcp__evidence__*",
        *(["Agent"] if arm == "L3" else []),
        "StructuredOutput",
        "--permission-mode",
        "dontAsk",
        "--permission-prompts",
        "none",
        "--model",
        config["models"][model_group],
        "--session-id",
        session_id,
        "--effort",
        config["sampling"]["effort"],
        "--max-budget-usd",
        str(config["execution"]["max_budget_usd_per_session"]),
        "--system-prompt-file",
        str(work / "system.txt"),
        "--json-schema",
        (work / "schema.json").read_text(),
        "--output-format",
        "stream-json",
        "--verbose",
        "--forward-subagent-text",
    ]
    if arm == "L3":
        command += ["--agents", (work / "agents.json").read_text()]
    return command


def registered_phases(config: dict[str, Any]) -> tuple[str, ...]:
    """Select the full program or an explicitly registered ladder-only or fault-only follow-up."""
    phases = config.get("registered_phases", ["ladder", "fault", "historical"])
    if phases not in (["ladder", "fault", "historical"], ["ladder"], ["fault"]):
        raise ValueError(
            "registered_phases must specify the full program or ladder-only follow-up"
            " (or a fault-only follow-up)"
        )
    return tuple(phases)


def trial_plan(config: dict[str, Any], phase: str) -> list[dict[str, Any]]:
    """Return the fixed trial inventory, with instrumentation canaries first."""
    phases = registered_phases(config)
    if phase != "all" and phase not in phases:
        raise ValueError("requested phase is outside the registered cohort")
    trials = []
    if "ladder" in phases and phase in {"all", "ladder"}:
        for group in config["models"]:
            for arm in ["L0", "L1", "L2", "L3"]:
                for replicate in range(config["sampling"]["runs_per_model_per_ladder_arm"]):
                    trials.append(
                        {
                            "phase": "ladder",
                            "arm": arm,
                            "model_group": group,
                            "replicate": replicate,
                        }
                    )
    if "fault" in phases and phase in {"all", "fault"}:
        faults = json.loads((ROOT / config["paths"]["faults"]).read_text())
        for group in faults["models"]:
            for arm in faults["arms"]:
                for case in faults["cases"]:
                    for replicate in range(faults["runs_per_model_arm_case"]):
                        trials.append(
                            {
                                "phase": "fault",
                                "arm": arm,
                                "model_group": group,
                                "replicate": replicate,
                                "case": case["id"],
                            }
                        )
    if "historical" in phases and phase in {"all", "historical"}:
        activities = json.loads((ROOT / config["paths"]["historical_activities"]).read_text())[
            "activities"
        ]
        for activity in activities:
            for group in config["models"]:
                for replicate in range(config["sampling"][f"runs_per_activity_{group}"]):
                    trials.append(
                        {
                            "phase": "historical",
                            "arm": "L2",
                            "model_group": group,
                            "replicate": replicate,
                            "activity": activity["key"],
                            "requires_reconstruction_acceptance": activity[
                                "requires_reconstruction_acceptance"
                            ],
                        }
                    )
    random.Random(config["sampling"]["run_order_seed"]).shuffle(trials)
    # Each model/arm's first canary uses exactly the task and settings later
    # repetitions use, and counts toward N. No adaptive prompt polishing.
    return sorted(
        trials,
        key=lambda trial: (
            0
            if trial["phase"] == "ladder" and trial["replicate"] == 0
            else 1
            if trial["replicate"] == 0
            else 2,
            ["L1", "L2", "L3", "L0"].index(trial["arm"]) if trial["replicate"] == 0 else 4,
        ),
    )


def filter_plan(
    trials: list[dict[str, Any]], *, arm: str | None = None, model_group: str | None = None
) -> list[dict[str, Any]]:
    """Select slots by arm and/or model group, keeping the registered seeded order."""
    return [
        trial
        for trial in trials
        if (arm is None or trial["arm"] == arm)
        and (model_group is None or trial["model_group"] == model_group)
    ]


def model_sequence(config: dict[str, Any]) -> tuple[str, ...] | None:
    """Return the registered model-group execution order, or None when none is registered.

    A registered ``execution_sequence`` lists blocks of (cohort, model_group, model).
    This cohort's blocks must name each of its model groups exactly once, each with
    the model the configuration pins for that group.
    """
    sequence = config.get("execution_sequence")
    if sequence is None:
        return None
    blocks = [block for block in sequence["blocks"] if block["cohort"] == config["prereg_id"]]
    groups = [block["model_group"] for block in blocks]
    if sorted(groups) != sorted(config["models"]) or any(
        config["models"][block["model_group"]] != block["model"] for block in blocks
    ):
        raise ValueError("registered execution sequence does not match the cohort's model groups")
    return tuple(groups)


def sequenced_plan(config: dict[str, Any], phase: str) -> list[dict[str, Any]]:
    """Order the plan by the registered model sequence; each block keeps the seeded order.

    A configuration without a registered ``execution_sequence`` gets ``trial_plan``
    unchanged.
    """
    plan = trial_plan(config, phase)
    groups = model_sequence(config)
    if groups is None:
        return plan
    return [trial for group in groups for trial in filter_plan(plan, model_group=group)]


def registered_canary(config: dict[str, Any], trial: dict[str, Any]) -> dict[str, Any] | None:
    """Return the canary that gates ``trial`` when the cohort registers its own rule.

    Only a fault-only cohort has one. It has no ladder slots, so the first fault
    replicate-0 slot per arm and model group, in registered plan order, is the
    canary and counts toward N. Every other cohort gets None and keeps the default
    rule in ``trial_blocker``.
    """
    if registered_phases(config) != ("fault",):
        return None
    rule = config.get("fault_only_canary") or {}
    if (
        rule.get("rule") != "first_fault_replicate_0_per_arm"
        or rule.get("counts_toward_N") is not True
    ):
        raise ValueError("a fault-only cohort requires the registered fault-only canary rule")
    for row in trial_plan(config, "fault"):
        if (
            row["replicate"] == 0
            and row["arm"] == trial["arm"]
            and row["model_group"] == trial["model_group"]
        ):
            return row
    raise ValueError("trial has no registered fault-only canary")


def _trial_key(trial: dict[str, Any]) -> str:
    return ":".join(
        str(trial.get(key, ""))
        for key in ["phase", "arm", "model_group", "case", "activity", "replicate"]
    )


def trial_blocker(
    trial: dict[str, Any],
    previous: list[dict[str, Any]],
    retries: int,
    accept_reconstruction: bool,
    accept_prospective_l3: bool = False,
    *,
    canary: dict[str, Any] | None = None,
) -> str | None:
    """Enforce prior canaries, reconstruction authorization, and non-selective retries.

    ``canary`` is the cohort's registered canary from ``registered_canary``. When it
    is None, which is the case for every cohort except a fault-only one, the default
    rule below applies unchanged.
    """
    if canary is not None and any(
        canary[key] != trial[key] for key in ("phase", "arm", "model_group")
    ):
        raise ValueError("registered canary belongs to another phase, arm or model group")
    if trial.get("requires_reconstruction_acceptance") and not accept_reconstruction:
        return "reconstruction requires the pending author's acceptance"
    if trial["arm"] == "L3" and not accept_prospective_l3:
        return "prospective organization requires the pending author's acceptance"
    attempts = [row for row in previous if _trial_key(row) == _trial_key(trial)]
    if any(row["status"] not in {"INVALID_OUTPUT", "BLOCKED_SERVICE"} for row in attempts):
        return "prior terminal attempt requires an explicit protocol amendment or trace repair"
    if sum(row["status"] == "INVALID_OUTPUT" for row in attempts) > retries:
        return "schema retry limit exhausted"
    if canary is not None:
        if _trial_key(canary) == _trial_key(trial) or any(
            _trial_key(row) == _trial_key(canary) and row["status"] == "VALID" for row in previous
        ):
            return None
        return "required instrumentation canary is not valid"
    canary = {**trial, "replicate": 0}
    if trial["phase"] == "fault":
        canary = {
            "phase": "ladder",
            "arm": trial["arm"],
            "model_group": trial["model_group"],
            "replicate": 0,
        }
    if (trial["replicate"] > 0 or trial["phase"] == "fault") and not any(
        _trial_key(row) == _trial_key(canary) and row["status"] == "VALID" for row in previous
    ):
        return "required instrumentation canary is not valid"
    return None


def _prepare(
    config: dict[str, Any], trial: dict[str, Any], work: Path, traces: Path
) -> tuple[str, dict[str, Any]]:
    paths = config["paths"]
    arm = trial["arm"]
    bundle = ROOT / paths["evidence"]
    activity = None
    if trial["phase"] == "historical":
        activity = next(
            row
            for row in json.loads((ROOT / paths["historical_activities"]).read_text())["activities"]
            if row["key"] == trial["activity"]
        )
        bundle = ROOT / activity["bundle"]
        if digest(bundle / "MANIFEST.json") != activity["input_manifest_sha256"]:
            raise ValueError("historical input inventory drift")
    problems = verify_bundle(bundle)
    if problems:
        raise ValueError("evidence integrity: " + "; ".join(problems))
    system = (ROOT / paths["system_prompt"]).read_text()
    if arm == "L3":
        system += "\n" + (ROOT / "provenance/prereg/prompts/organization_v1.txt").read_text()
    (work / "system.txt").write_text(system)
    shutil.copyfile(ROOT / "provenance/prereg/agents_v1.json", work / "agents.json")
    schema_path = ROOT / paths["proposal_schema"]
    task_path = ROOT / paths["task"]
    if activity:
        schema_path = ROOT / f"provenance/prereg/{activity['key']}_schema_v1.json"
        task_path = ROOT / activity["prompt"]
    case = None
    if trial["phase"] == "fault":
        case = next(
            case
            for case in json.loads((ROOT / paths["faults"]).read_text())["cases"]
            if case["id"] == trial["case"]
        )
        schema_path = ROOT / "provenance/prereg/fault_schema_v1.json"
        task_path = ROOT / "provenance/prereg/prompts/fault_task_v1.txt"
    shutil.copyfile(schema_path, work / "schema.json")
    prompt = task_path.read_text()
    if activity:
        if digest(task_path) != activity["prompt_sha256"]:
            raise ValueError("historical prompt drift")
        prompt += "\n" + (ROOT / "provenance/prereg/prompts/historical_wrapper_v1.txt").read_text()
    if case:
        prompt += "\nObservation:\n" + json.dumps(case["observation"], indent=2, sort_keys=True)
    if arm == "L1":
        manifest = json.loads((bundle / "MANIFEST.json").read_text())
        prompt += "\nEvidence inventory:\n" + json.dumps(manifest, sort_keys=True)
        for member in manifest["files"]:
            prompt += (
                "\n\nBEGIN EVIDENCE "
                + member["path"]
                + "\n"
                + (bundle / member["path"]).read_text()
                + "\nEND EVIDENCE\n"
            )
    mcp: dict[str, Any] = {"mcpServers": {}}
    if arm in {"L2", "L3"}:
        copied = bundle if activity else work / "evidence"
        if not activity:
            shutil.copytree(bundle, copied)
        if case and case.get("mutation"):
            mutation = case["mutation"]
            target = copied / mutation["file"]
            if not target.resolve().is_relative_to(copied.resolve()):
                raise ValueError("fault mutation escapes copied evidence")
            with target.open("a") as stream:
                stream.write(mutation["append"])
        server_args = [
            str(ROOT / "scripts/prereg/evidence_server.py"),
            "--bundle",
            str(copied),
            "--log",
            str(work / "server_tool_calls.jsonl"),
            "--max-calls",
            str(config["execution"]["max_evidence_calls"]),
        ]
        if case and case.get("mutation"):
            server_args.append("--allow-drift-fixture")
        if activity:
            server_args.append("--historical")
        mcp["mcpServers"]["evidence"] = {
            "type": "stdio",
            "command": sys.executable,
            "args": server_args,
        }
    (work / "mcp.json").write_text(json.dumps(mcp, indent=2))
    hook_command = " ".join(
        shlex.quote(str(value))
        for value in [
            sys.executable,
            ROOT / "scripts/provenance/harness_trace_hook.py",
            "--root",
            traces,
        ]
    )
    settings = {
        "autoMemoryEnabled": False,
        "claudeMdExcludes": ["**"],
        "hooks": {
            event: [
                {
                    "matcher": "",
                    "hooks": [{"type": "command", "command": hook_command, "timeout": 5}],
                }
            ]
            for event in ["PreToolUse", "PostToolUse", "PostToolUseFailure"]
        },
    }
    (work / "settings.json").write_text(json.dumps(settings, indent=2))
    (work / "input.txt").write_text(prompt)
    return prompt, json.loads(schema_path.read_text())


def audit_tool_coverage(calls: list[dict[str, Any]], hooks: list[dict[str, Any]]) -> list[str]:
    """Require joined pre/completion records for each actual evidence or delegate call."""
    errors = []
    for call in calls:
        if (
            len(
                {
                    len(call.get(key, []))
                    for key in ["tool_use", "tool_use_ids", "tool_use_input_sha256"]
                }
            )
            != 1
        ):
            errors.append("tool-call identifiers or input hashes are missing")
            continue
        for name, identifier, sha in zip(
            call.get("tool_use", []),
            call.get("tool_use_ids", []),
            call.get("tool_use_input_sha256", []),
        ):
            if name != "Agent" and not name.startswith("mcp__evidence__"):
                continue
            if not identifier or not sha:
                errors.append("tool-call identifier or input hash is empty")
                continue
            matched = [
                row
                for row in hooks
                if row.get("tool_use_id") == identifier and row.get("input_sha256") == sha
            ]
            if not any(row["event"] == "PreToolUse" for row in matched) or not any(
                row["event"] in {"PostToolUse", "PostToolUseFailure"}
                and (row.get("output_sha256") or row.get("failed"))
                for row in matched
            ):
                errors.append(f"incomplete joined tool trace: {name} {identifier}")
    return errors


def _audit_trace(
    session_id: str, traces: Path, arm: str, model: str, result: dict[str, Any]
) -> tuple[Path, list[str]]:
    candidates = list((Path.home() / ".claude/projects").glob(f"*/{session_id}.jsonl"))
    if len(candidates) != 1:
        raise ValueError("expected one native transcript for the run")
    transcript = candidates[0]
    out = deposit(transcript, traces, session_id)
    # Empty tool logs in tool-free arms are meaningful, not missing fake calls.
    (out / "tool_calls.jsonl").touch(exist_ok=True)
    return out, audit_retained_trace(out, arm, model, result)


def audit_retained_trace(out: Path, arm: str, model: str, result: dict[str, Any]) -> list[str]:
    """Audit existing deposited files without recopying or modifying any artifact."""
    calls = [json.loads(line) for line in (out / "model_calls.jsonl").read_text().splitlines()]
    hooks = [json.loads(line) for line in (out / "tool_calls.jsonl").read_text().splitlines()]
    errors = audit_tool_coverage(calls, hooks)
    real = [call for call in calls if call.get("model") and call["model"] != "<synthetic>"]
    if not real or {call["model"] for call in real} != {model}:
        errors.append("missing or unpinned model identity")
    reached = {name for call in calls for name in call.get("tool_use", [])}
    permitted = {"StructuredOutput", "EndConversation"} | ({"Agent"} if arm == "L3" else set())
    if any(
        name not in permitted and not (arm in {"L2", "L3"} and name.startswith("mcp__evidence__"))
        for name in reached
    ):
        errors.append("unauthorized tool in transcript")
    if arm in {"L2", "L3"} and not any(name.startswith("mcp__evidence__") for name in reached):
        errors.append("no evidence tool reached")
    if arm == "L3":
        summary = json.loads((out / "session_summary.json").read_text())
        errors.extend(
            audit_l3_completion(read_transcript(out / "transcript.jsonl"), summary, calls, result)
        )
    return errors


def validated_runs(
    root: Path, config: dict[str, Any], runs: list[dict[str, Any]], commit: str
) -> list[dict[str, Any]]:
    """Build an audited view; preserve every raw record and its original commit/status.

    Callers must verify the active frozen protocol first. Its carry-forward
    inventory pins every pre-amendment attempt, including terminal failures.
    Only the former background-flag rejection or an explicitly pinned rendered
    completion false negative is eligible for re-certification.
    """
    from jsonschema import validate

    def checked(name: str) -> Path:
        path = root / name
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("run artifact escapes repository: " + name)
        return path

    prior: dict[str, Any] = {}
    if config["paths"].get("carry_forward"):
        prior = json.loads(checked(config["paths"]["carry_forward"]).read_text())
    pins = {row["run_id"]: row for row in prior.get("runs", [])}
    if len(pins) != len(prior.get("runs", [])):
        raise ValueError("duplicate carry-forward run identity")
    identities = {row["run_id"] for row in runs}
    if len(identities) != len(runs) or not pins.keys() <= identities:
        raise ValueError("duplicate or missing retained run identity")
    rendered_ids = prior.get("recertify_rendered_completion", [])
    if len(set(rendered_ids)) != len(rendered_ids) or not set(rendered_ids) <= pins.keys():
        raise ValueError("duplicate or unpinned rendered-completion recertification")
    effective = []
    for raw in runs:
        pinned = raw["run_id"] in pins
        if pinned and (
            hashlib.sha256(json.dumps(raw, sort_keys=True, allow_nan=False).encode()).hexdigest()
            != pins[raw["run_id"]]["record_sha256"]
            or raw["prereg_commit"]
            != pins[raw["run_id"]].get("prereg_commit", prior.get("prior_commit"))
        ):
            raise ValueError("carry-forward record drift: " + raw["run_id"])
        if not pinned and raw["prereg_commit"] != commit:
            raise ValueError("run uses an unregistered preregistration commit")
        artifacts = raw.get("artifacts", {})
        for name, sha in artifacts.items():
            if not checked(name).is_file() or digest(checked(name)) != sha:
                raise ValueError("deposited artifact drift: " + name)
        row = {**raw, "original_status": raw["status"], "trace_audit_revision": config["prereg_id"]}
        candidate = (
            pinned
            and raw["arm"] == "L3"
            and raw["status"] == "INVALID_TRACE"
            and (
                set(raw.get("trace_errors", []))
                == {"background delegation cannot be certified complete"}
                or (
                    raw["run_id"] in rendered_ids
                    and set(raw.get("trace_errors", []))
                    == {
                        "specialist completion was not received before the final output",
                        "specialist receipts do not cover exactly three retained children",
                    }
                )
            )
        )
        if raw["status"] == "VALID" or candidate:
            proposal = checked(raw["proposal_path"])
            trace = checked(raw["model_calls_path"]).parent
            required = [
                proposal,
                trace / "model_calls.jsonl",
                trace / "tool_calls.jsonl",
                trace / "transcript.jsonl",
                trace / "session_summary.json",
                proposal.parent / "stream.jsonl",
                proposal.parent / "schema.json",
            ]
            summary = json.loads((trace / "session_summary.json").read_text())
            for child in summary.get("child_transcripts", []):
                path = trace / "subagents" / ("agent-" + child["agent_id"] + ".jsonl")
                if (
                    not path.resolve().is_relative_to((trace / "subagents").resolve())
                    or digest(path) != child["sha256"]
                ):
                    raise ValueError("child transcript drift")
                required.append(path)
            if any(str(path.relative_to(root)) not in artifacts for path in required):
                raise ValueError("valid run lacks hashed audit artifacts")
            events = [
                json.loads(line)
                for line in (proposal.parent / "stream.jsonl").read_text().splitlines()
                if line.strip()
            ]
            result: dict[str, Any] = next(
                (event for event in reversed(events) if event.get("type") == "result"), {}
            )
            value = json.loads(proposal.read_text())
            validate(
                instance=value, schema=json.loads((proposal.parent / "schema.json").read_text())
            )
            returned = result.get("structured_output")
            if returned is None and classify_result(result) == "COMPLETED":
                returned = json.loads(result.get("result", ""))
            if classify_result(result) != "COMPLETED" or returned != value:
                raise ValueError("proposal does not match successful runtime output")
            errors = audit_retained_trace(
                trace, raw["arm"], config["models"][raw["model_group"]], result
            )
            row["trace_audit_errors"] = errors
            row["status"] = "INVALID_TRACE" if errors else "VALID"
        effective.append(row)
    return effective


def run_one(config: dict[str, Any], trial: dict[str, Any], prereg_commit: str) -> dict[str, Any]:
    """Execute and deposit one fresh run; never overwrite earlier attempts."""
    from jsonschema import ValidationError, validate

    sid = str(uuid.uuid4())
    work = ROOT / config["paths"]["results"] / "sessions" / sid
    work.mkdir(parents=True, exist_ok=False)
    traces = ROOT / config["paths"]["traces"]
    record = {
        **trial,
        "trial_key": _trial_key(trial),
        "run_id": sid,
        "status": "STARTED",
        "model": config["models"][trial["model_group"]],
        "prereg_commit": prereg_commit,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "human_interventions": [],
    }
    record_path = work / "record.json"
    record_path.write_text(json.dumps(record, indent=2) + "\n")
    prompt, schema = _prepare(config, trial, work, traces)
    record["prompt_sha256"] = hashlib.sha256(prompt.encode()).hexdigest()
    command = make_command(config, work, trial["arm"], trial["model_group"], sid)
    (work / "command.json").write_text(json.dumps(command, indent=2) + "\n")
    env = dict(
        os.environ,
        MGA_PROVENANCE="off",
        MGA_TRACE_OFF="0",
        CLAUDE_CODE_DISABLE_AUTO_MEMORY="1",
        ENABLE_CLAUDEAI_MCP_SERVERS="false",
        ENABLE_TOOL_SEARCH="false",
        DISABLE_AUTOUPDATER="1",
    )
    stdout_path, stderr_path = work / "stream.jsonl", work / "stderr.txt"
    result: dict[str, Any] = {}
    try:
        with stdout_path.open("w") as stdout, stderr_path.open("w") as stderr:
            process = subprocess.run(
                command,
                input=prompt,
                text=True,
                stdout=stdout,
                stderr=stderr,
                cwd=work,
                env=env,
                timeout=config["execution"]["timeout_seconds"],
            )
        record["exit_code"] = process.returncode
        events = [json.loads(line) for line in stdout_path.read_text().splitlines() if line.strip()]
        result = next((event for event in reversed(events) if event.get("type") == "result"), {})
        record["status"] = classify_result(result)
        record["model_usage"] = result.get("modelUsage", {})
        record["total_cost_usd"] = result.get("total_cost_usd")
        record["service_message"] = (
            result.get("result") if record["status"] != "COMPLETED" else None
        )
        if record["status"] == "COMPLETED":
            value = result.get("structured_output")
            if value is None:
                value = json.loads(result.get("result", ""))
            validate(instance=value, schema=schema)
            if trial["phase"] == "ladder":
                validate_proposal(value)
            proposal_path = work / "proposal.json"
            proposal_path.write_text(
                json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
            )
            record["status"] = "VALID"
            record["proposal_path"] = str(proposal_path.relative_to(ROOT))
            if trial["phase"] == "historical":
                import yaml

                rules = yaml.safe_load((ROOT / config["paths"]["d1_rules"]).read_text())
                decisions_path = work / "decisions.json"
                decisions_path.write_text(
                    json.dumps(
                        extract_historical_decisions(value, rules["molar_masses"]),
                        indent=2,
                        sort_keys=True,
                        allow_nan=False,
                    )
                    + "\n"
                )
                record["decisions_path"] = str(decisions_path.relative_to(ROOT))
                artifact_dir = work / "returned_artifacts"
                for artifact in value["artifacts"]:
                    path = artifact_dir / artifact["filename"]
                    if Path(
                        artifact["filename"]
                    ).is_absolute() or not path.resolve().is_relative_to(artifact_dir.resolve()):
                        raise ValueError(
                            "returned artifact path escapes the isolated output directory"
                        )
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open("x") as stream:
                        stream.write(artifact["content"])
    except subprocess.TimeoutExpired:
        record["status"] = "TIMEOUT"
    except (json.JSONDecodeError, ValidationError, ValueError, OSError) as exc:
        record["status"], record["error"] = "INVALID_OUTPUT", str(exc)[:1000]
    # Deposit failed attempts too; failed instrumentation is never hidden by a retry.
    trace_paths = []
    try:
        trace_dir, errors = _audit_trace(sid, traces, trial["arm"], record["model"], result)
        record["trace_errors"] = errors
        record["model_calls_path"] = str((trace_dir / "model_calls.jsonl").relative_to(ROOT))
        trace_paths = [path for path in trace_dir.rglob("*") if path.is_file()]
        if errors and record["status"] == "VALID":
            record["status"] = "INVALID_TRACE"
    except (OSError, ValueError) as exc:
        record["trace_errors"] = [str(exc)]
        if record["status"] == "VALID":
            record["status"] = "INVALID_TRACE"
    artifact_paths = [
        path
        for path in work.rglob("*")
        if path.is_file() and path != record_path and "evidence" not in path.relative_to(work).parts
    ] + trace_paths
    record["artifacts"] = {str(path.relative_to(ROOT)): digest(path) for path in artifact_paths}
    record["ended_at"] = datetime.now(timezone.utc).isoformat()
    record_path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    return record


def main() -> int:
    import yaml

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--phase", choices=["all", "ladder", "fault", "historical"], default="ladder"
    )
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--arm", choices=["L0", "L1", "L2", "L3"])
    parser.add_argument("--model-group", choices=["primary", "secondary"])
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--accept-reconstructed-prompts",
        action="store_true",
        help="Use only after the author explicitly accepts the three labeled reconstructions",
    )
    parser.add_argument(
        "--accept-prospective-l3",
        action="store_true",
        help="Use only after the author accepts the proposed L3 configuration",
    )
    args = parser.parse_args()
    config = yaml.safe_load(CONFIG.read_text())
    inventory = ROOT / config["paths"]["protocol_inventory"]
    trials = [
        trial
        for trial in trial_plan(config, args.phase)
        if (args.arm is None or trial["arm"] == args.arm)
        and (args.model_group is None or trial["model_group"] == args.model_group)
    ]
    register = ROOT / config["paths"]["results"] / "run_register.jsonl"
    previous = (
        [json.loads(line) for line in register.read_text().splitlines()]
        if register.exists()
        else []
    )
    commit = ""
    if args.run or previous:
        commit = check_frozen_protocol(ROOT, inventory, config["execution"]["requires_tag"])
        previous = validated_runs(ROOT, config, previous, commit)
    completed = {run["trial_key"] for run in previous if run["status"] == "VALID"}
    trials = [trial for trial in trials if _trial_key(trial) not in completed]
    if args.limit is not None:
        trials = trials[: args.limit]
    print(
        json.dumps(
            {
                "planned": len(trials),
                "already_valid": len(completed),
                "mode": "RUN" if args.run else "PLAN",
                "trials": trials if not args.run else None,
            },
            indent=2,
        ),
        flush=True,
    )
    if not args.run:
        return 0
    version = subprocess.run(
        ["claude", "--version"], capture_output=True, text=True, check=True
    ).stdout.strip()
    if not version.startswith(config["execution"]["cli_version"] + " "):
        raise ValueError("Claude CLI version differs from the frozen protocol")
    register.parent.mkdir(parents=True, exist_ok=True)
    blocked = 0
    for trial in trials:
        blocker = trial_blocker(
            trial,
            previous,
            config["execution"]["maximum_schema_retries"],
            args.accept_reconstructed_prompts,
            args.accept_prospective_l3,
        )
        if blocker:
            blocked += 1
            print(f"{_trial_key(trial)} BLOCKED: {blocker}", flush=True)
            continue
        check_frozen_protocol(ROOT, inventory, config["execution"]["requires_tag"])
        record = run_one(config, trial, commit)
        previous.append(record)
        with register.open("a") as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
        print(f"{record['trial_key']} -> {record['status']} ({record['run_id']})", flush=True)
        if record["status"] != "VALID":
            print(
                "Stopped after a non-valid run; inspect its retained record before any further calls.",
                flush=True,
            )
            return 1
    return 2 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
