"""Execute the separately registered Codex cohort; default to a read-only plan."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from microgrowagents.analysis.agentic_evidence import digest, verify_bundle
from microgrowagents.analysis.agentic_evaluation import (
    extract_historical_decisions,
    validate_proposal,
)
from codex_runtime import (
    audit_session,
    execute,
    make_command,
    read_jsonl,
    retain_native,
    model_calls,
)
from evidence_server import TOOLS, HISTORICAL_TOOLS
from run_program import check_frozen_protocol, trial_plan, trial_blocker, _trial_key
from codex_tool_policy import POLICY_IDS, SURFACE_POLICY_ID, registered_policy, validate_catalog

CONFIG = ROOT / "provenance/prereg/agentic_prereg_codex_v2_2_8.yaml"
ROLES = ("evidence-specialist", "genome-specialist", "audit-specialist")


def require_config_member(root: Path, inventory: Path, config_path: Path) -> None:
    """Do not let an unregistered configuration borrow another protocol's tag."""
    if not config_path.resolve().is_relative_to(root.resolve()):
        raise ValueError("configuration is outside the registered repository")
    relative = config_path.resolve().relative_to(root.resolve()).as_posix()
    rows = [row for row in json.loads(inventory.read_text())["files"] if row["path"] == relative]
    if len(rows) != 1 or rows[0]["sha256"] != digest(config_path):
        raise ValueError("selected configuration is absent or differs from its protocol inventory")


def write_json(path: Path, value: Any) -> None:
    """Write finite JSON to an already isolated session directory."""
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def retained_artifact_paths(work: Path) -> set[Path]:
    """Inventory the retained session, excluding its record and prepared evidence mount."""
    return {
        path
        for path in work.rglob("*")
        if path.is_file()
        and path != work / "record.json"
        and path.relative_to(work).parts[0] != "evidence"
    }


def tool_names(config: dict[str, Any]) -> list[str]:
    """Resolve the exact allowlist for this role and input type."""
    if config["arm"] not in {"L2", "L3"}:
        return []
    return (
        [name for name, _, _ in TOOLS]
        + ([name for name, _, _ in HISTORICAL_TOOLS] if config.get("historical") else [])
        + (["delegate_specialist"] if config["arm"] == "L3" else [])
    )


def audit_work(work: Path, runtime: dict[str, Any]) -> dict[str, Any]:
    """Recompute certification from deposited native, CLI and server evidence."""
    policy = runtime.get("tool_policy")
    if policy is not None:
        if policy.get("id") not in POLICY_IDS:
            raise ValueError("unregistered Codex tool policy")
        validate_catalog(
            work / "model_catalog.json",
            policy["catalog_sha256"],
            runtime["model"],
            policy_id=policy["id"],
            arm=runtime["arm"],
        )
    stream, native = read_jsonl(work / "stream.jsonl"), read_jsonl(work / "native.jsonl")
    result = audit_session(
        stream,
        native,
        read_jsonl(work / "server_tool_calls.jsonl")
        if (work / "server_tool_calls.jsonl").exists()
        else [],
        model=runtime["model"],
        cli_version=runtime["cli_version"],
        arm=runtime["arm"],
        allowed_tools=set(tool_names(runtime)),
        answer=json.loads((work / "answer.json").read_text()),
        effort=runtime.get("effort", "high"),
        allow_empty_discovery=policy is not None,
    )
    if policy is not None:
        from codex_dispatch_audit import audit_dispatch

        dispatch = audit_dispatch(
            work,
            stream,
            native,
            model=runtime["model"],
            arm=runtime["arm"],
            enforce_surface=policy["id"] == SURFACE_POLICY_ID,
        )
        diagnostics = dispatch.get("dispatch_reconnect_diagnostics", [])
        if diagnostics and not dispatch["errors"] and runtime["cli_version"] == "0.154.0":
            result["errors"] = [error for error in result["errors"]
                                if error != "CLI reports execution failure"]
            result["runtime_diagnostics"].extend(diagnostics)
        result["errors"].extend(dispatch.pop("errors"))
        result.update(dispatch)
    return result


def certify_answer(work: Path, runtime: dict[str, Any], schema: dict[str, Any]) -> dict[str, Any]:
    """Permit schema retries only after the native execution itself validates."""
    from jsonschema import ValidationError, validate
    from codex_delegation_audit import rejected_delegation_tasks

    try:
        audit = audit_work(work, runtime)
        errors = audit["errors"] + audit_children(work, runtime)
        if not errors and runtime["arm"] == "L3":
            audit["delegation_argument_rejections"] = len(rejected_delegation_tasks(work))
    except (OSError, ValueError, KeyError) as exc:
        return {"status": "INVALID_TRACE", "trace_errors": [str(exc)]}
    result = {k: v for k, v in audit.items() if k != "errors"}
    result.update(status="INVALID_TRACE" if errors else "VALID", trace_errors=errors)
    if not errors:
        try:
            validate(json.loads((work / "answer.json").read_text()), schema)
        except ValidationError as exc:
            result.update(status="INVALID_OUTPUT", error=str(exc)[:1500])
    return result


def audit_children(work: Path, runtime: dict[str, Any]) -> list[str]:
    """Require all three independent child traces and parent-delivered receipts."""
    children = sorted((work / "children").glob("*"))
    if runtime["arm"] != "L3":
        return ["unexpected child sessions outside L3"] if children else []
    if {p.name for p in children} != set(ROLES):
        return ["L3 requires exactly the three registered child directories"]
    errors: list[str] = []
    ids: list[str] = []
    for child in children:
        try:
            audit = audit_work(child, {**runtime, "arm": "L2"})
            record = json.loads((child / "record.json").read_text())
            if record["status"] != "VALID" or audit["errors"]:
                errors.append(f"child {child.name} lacks valid native completion")
            if record.get("thread_id") != audit["thread_id"]:
                errors.append(f"child {child.name} thread mismatch")
            ids.append(audit["thread_id"])
            if (child / "children").exists():
                errors.append("nested delegation is unregistered")
        except (OSError, ValueError, KeyError) as exc:
            errors.append(f"child {child.name}: {exc}")
    if len(set(ids)) != 3:
        errors.append("child native identities are not three distinct sessions")
    delivered = []
    try:
        from codex_delegation_audit import rejected_delegation_tasks, verify_delegation_delivery

        rejected = rejected_delegation_tasks(work)
        for event in read_jsonl(work / "stream.jsonl"):
            item = event.get("item", {})
            if event.get("type") == "item.completed" and item.get("tool") == "delegate_specialist":
                if item.get("id") in rejected:
                    continue
                delivered.append(verify_delegation_delivery(work, item))
        if (
            len(delivered) != 3
            or set(delivered) != set(ROLES)
            or delivered[-1] != "audit-specialist"
        ):
            errors.append("parent specialist completions differ from registered roles/order")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        errors.append("specialist delivery join: " + str(exc))
    return errors


def run_model(
    work: Path,
    runtime: dict[str, Any],
    prompt: str,
    system: str,
    schema: dict[str, Any],
    *,
    child: bool = False,
) -> dict[str, Any]:
    """Launch one fresh CLI session and retain failures before returning its status."""
    (work / "cwd").mkdir()
    (work / "input.txt").write_text(prompt)
    (work / "system.txt").write_text(system)
    write_json(work / "schema.json", schema)
    write_json(work / "runtime.json", runtime)
    server = [
        sys.executable,
        str(ROOT / "scripts/prereg/codex_evidence_server.py"),
        "--config",
        str(work / "runtime.json"),
    ]
    policy = runtime.get("tool_policy")
    catalog = None
    if policy is not None:
        if policy.get("id") not in POLICY_IDS:
            raise ValueError("unregistered Codex tool policy")
        source = Path(policy["catalog_path"])
        validate_catalog(
            source,
            policy["catalog_sha256"],
            runtime["model"],
            policy_id=policy["id"],
            arm=runtime["arm"],
        )
        catalog = work / "model_catalog.json"
        shutil.copyfile(source, catalog)
    command = make_command(
        work,
        model=runtime["model"],
        arm=runtime["arm"],
        server=server,
        tools=tool_names(runtime),
        effort=runtime.get("effort", "high"),
        executable=runtime.get("executable", "codex"),
        catalog=catalog,
        registered_surface=policy is not None and policy["id"] == SURFACE_POLICY_ID,
    )
    write_json(work / "command.json", command)
    record: dict[str, Any] = {
        "status": "STARTED",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "model": runtime["model"],
        "prompt_sha256": digest(work / "input.txt"),
    }
    write_json(work / "record.json", record)
    try:
        record["exit_code"] = execute(
            command,
            prompt,
            work,
            runtime["deadline"] - time.time(),
            child=child,
            dispatch_trace=policy is not None,
            deadline=runtime["deadline"],
        )
        record["status"] = "COMPLETED" if record["exit_code"] == 0 else "MODEL_ERROR"
    except subprocess.TimeoutExpired:
        record["status"] = "TIMEOUT"
    except subprocess.SubprocessError as exc:
        record["status"], record["error"] = "MODEL_ERROR", str(exc)
    except OSError as exc:
        record["status"], record["error"] = "BLOCKED_SERVICE", str(exc)
    cleanup_failure = work / "cleanup_failure.json"
    if cleanup_failure.exists():
        record["cleanup_error"] = json.loads(cleanup_failure.read_text())
    try:
        retain_native(work)
        with (work / "model_calls.jsonl").open("x") as stream:
            for call in model_calls(read_jsonl(work / "native.jsonl")):
                stream.write(json.dumps(call, sort_keys=True) + "\n")
    except (OSError, ValueError) as exc:
        record["trace_errors"] = [str(exc)]
    if record["status"] == "COMPLETED":
        record.update(certify_answer(work, runtime, schema))
    record["ended_at"] = datetime.now(timezone.utc).isoformat()
    write_json(work / "record.json", record)
    return record


def prepare(
    config: dict[str, Any], trial: dict[str, Any], work: Path
) -> tuple[dict[str, Any], str, str, dict[str, Any]]:
    """Build the registered input delivery without exposing scoring references."""
    paths = config["paths"]
    bundle = ROOT / paths["evidence"]
    task, schema = ROOT / paths["task"], ROOT / paths["proposal_schema"]
    activity = None
    if trial["phase"] == "historical":
        activity = next(
            a
            for a in json.loads((ROOT / paths["historical_activities"]).read_text())["activities"]
            if a["key"] == trial["activity"]
        )
        bundle, task = ROOT / activity["bundle"], ROOT / activity["prompt"]
        schema = ROOT / f"provenance/prereg/{activity['key']}_schema_v1.json"
        if (
            digest(bundle / "MANIFEST.json") != activity["input_manifest_sha256"]
            or digest(task) != activity["prompt_sha256"]
        ):
            raise ValueError("historical input or prompt drift")
    problems = verify_bundle(bundle)
    if problems:
        raise ValueError("evidence integrity: " + "; ".join(problems))
    case = None
    if trial["phase"] == "fault":
        case = next(
            c
            for c in json.loads((ROOT / paths["faults"]).read_text())["cases"]
            if c["id"] == trial["case"]
        )
        task, schema = (
            ROOT / "provenance/prereg/prompts/fault_task_v1.txt",
            ROOT / "provenance/prereg/fault_schema_v1.json",
        )
    prompt = task.read_text()
    if activity:
        prompt += "\n" + (ROOT / "provenance/prereg/prompts/historical_wrapper_v1.txt").read_text()
        prompt += "\nInput fidelity limitations for this repetition:\n" + activity["fidelity"]
    if case:
        prompt += "\nObservation:\n" + json.dumps(case["observation"], indent=2, sort_keys=True)
    if trial["arm"] == "L1":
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
    if case and case.get("mutation"):
        copied = work / "evidence"
        shutil.copytree(bundle, copied)
        mutation = case["mutation"]
        target = copied / mutation["file"]
        if not target.resolve().is_relative_to(copied.resolve()):
            raise ValueError("fault path escapes the isolated copy")
        with target.open("a") as stream:
            stream.write(mutation["append"])
        bundle = copied
    system = (ROOT / paths["system_prompt"]).read_text()
    if trial["arm"] == "L3":
        system += "\n" + (ROOT / paths["organization_prompt"]).read_text()
    runtime = {
        "work": str(work),
        "bundle": str(bundle),
        "arm": trial["arm"],
        "model": config["models"][trial["model_group"]],
        "cli_version": config["execution"]["cli_version"],
        "effort": config["sampling"]["effort"],
        "max_calls": config["execution"]["max_evidence_calls"],
        "deadline": time.time() + config["execution"]["timeout_seconds"],
        "budget_path": str(work / "evidence_call_budget.txt"),
        "historical": activity is not None,
        "allow_drift": bool(case and case.get("mutation")),
        "agents_path": str(ROOT / paths["agents"]),
        "base_system": str(ROOT / paths["system_prompt"]),
        "root_input": str(work / "input.txt"),
    }
    if paths.get("tool_policy"):
        runtime["tool_policy"] = registered_policy(
            ROOT,
            paths["tool_policy"],
            runtime["model"],
            runtime["arm"],
            expected_id=config["execution"].get("tool_policy_id"),
        )
    return runtime, prompt, system, json.loads(schema.read_text())


def run_one(
    config: dict[str, Any],
    trial: dict[str, Any],
    commit: str,
    *,
    replacement: dict[str, Any] | None = None,
    deadline_replacement: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Retain a new attempt; never mutate the old provider's register or outputs."""
    import yaml

    if replacement is not None and deadline_replacement is not None:
        raise ValueError("overlapping replacement authorizations")
    sid = str(uuid.uuid4())
    work = ROOT / config["paths"]["results"] / "sessions" / sid
    work.mkdir(parents=True, exist_ok=False)
    runtime, prompt, system, schema = prepare(config, trial, work)
    authorized = replacement if replacement is not None else deadline_replacement
    if authorized is not None:
        from codex_infrastructure_audit import verify_replacement_input

        verify_replacement_input(authorized, prompt, system, schema)
    record = run_model(work, runtime, prompt, system, schema)
    record.update(
        {
            **trial,
            "trial_key": _trial_key(trial),
            "run_id": sid,
            "prereg_commit": commit,
            "cohort": config["prereg_id"],
            "human_interventions": [],
            "work_path": str(work.relative_to(ROOT)),
        }
    )
    if replacement is not None:
        record["infrastructure_replacement"] = {
            "source_run_id": replacement["run_id"],
            "registration": replacement["registration"],
        }
        record["human_interventions"] = [
            {
                "type": "REGISTERED_INFRASTRUCTURE_REPLACEMENT",
                **record["infrastructure_replacement"],
            }
        ]
    if deadline_replacement is not None:
        record["deadline_replacement"] = {
            "source_run_id": deadline_replacement["run_id"],
            "registration": deadline_replacement["registration"],
        }
        record["human_interventions"] = [{
            "type": "REGISTERED_DEADLINE_REPLACEMENT", **record["deadline_replacement"],
        }]
    if record["status"] == "VALID":
        record["model_calls_path"] = str((work / "model_calls.jsonl").relative_to(ROOT))
        value = json.loads((work / "answer.json").read_text())
        try:
            if trial["phase"] == "ladder":
                validate_proposal(value)
            if trial["phase"] == "historical":
                rules = yaml.safe_load((ROOT / config["paths"]["d1_rules"]).read_text())
                write_json(
                    work / "decisions.json",
                    extract_historical_decisions(value, rules["molar_masses"]),
                )
                record["decisions_path"] = str((work / "decisions.json").relative_to(ROOT))
            record["proposal_path"] = str((work / "answer.json").relative_to(ROOT))
        except ValueError as exc:
            record["status"], record["error"] = "INVALID_OUTPUT", str(exc)
    budget = work / "evidence_call_budget.txt"
    record["shared_evidence_calls"] = int(budget.read_text()) if budget.exists() else 0
    if record["shared_evidence_calls"] > config["execution"]["max_evidence_calls"]:
        record["status"] = "INVALID_TRACE"
        record.setdefault("trace_errors", []).append("shared evidence budget exceeded")
    record["artifacts"] = {
        str(p.relative_to(ROOT)): digest(p) for p in sorted(retained_artifact_paths(work))
    }
    write_json(work / "record.json", record)
    return record


def certified_historical_projection(
    root: Path,
    config: dict[str, Any],
    work: Path,
    entry: dict[str, Any],
) -> tuple[str, str]:
    """Verify a separately pinned projection against the original retained answer."""
    import yaml

    pin = entry["projection"]
    relative = Path(pin["path"])
    path = root / relative
    base = root / config["paths"]["results"] / "audit_amendments"
    if (
        relative.is_absolute()
        or not base.resolve().is_relative_to(root.resolve())
        or not path.resolve().is_relative_to(base.resolve())
        or not path.is_file()
        or digest(path) != pin["sha256"]
    ):
        raise ValueError("derived historical projection path or checksum differs")
    rules = yaml.safe_load((root / config["paths"]["d1_rules"]).read_text())
    expected = extract_historical_decisions(
        json.loads((work / "answer.json").read_text()), rules["molar_masses"]
    )
    actual = json.loads(path.read_text())
    if json.dumps(actual, sort_keys=True, allow_nan=False) != json.dumps(
        expected, sort_keys=True, allow_nan=False
    ):
        raise ValueError("derived historical projection differs from the original answer")
    return relative.as_posix(), pin["sha256"]


def validated_runs(
    root: Path, config: dict[str, Any], runs: list[dict[str, Any]], commit: str
) -> list[dict[str, Any]]:
    """Re-audit immutable attempts, including explicitly pinned audit corrections."""
    from codex_infrastructure_audit import authorize_interruption, verify_replacement_records
    from codex_delegation_audit import rejected_delegation_tasks
    from codex_carry_forward import load_carry_forward, session_directory
    from codex_deadline_amendment import authorize_deadline_retry, verify_deadline_replacements

    prior = load_carry_forward(root, config)
    if prior.get("register_prefix"):
        prefix = prior["register_prefix"]
        ledger = root / prefix["path"]
        if not ledger.resolve().is_relative_to(root.resolve()):
            raise ValueError("pinned ledger escapes repository")
        with ledger.open("rb") as stream:
            original = stream.read(prefix["size_bytes"])
        if (
            len(original) != prefix["size_bytes"]
            or hashlib.sha256(original).hexdigest() != prefix["sha256"]
        ):
            raise ValueError("original register prefix differs from its immutable pin")
    pins = {row["run_id"]: row for row in prior.get("runs", [])}
    identities = {row["run_id"] for row in runs}
    if len(pins) != len(prior.get("runs", [])) or not pins.keys() <= identities:
        raise ValueError("duplicate or missing pinned attempt identity")
    recertify = prior.get("recertify_presend_recovery", [])
    if len(set(recertify)) != len(recertify) or not set(recertify) <= pins.keys():
        raise ValueError("duplicate or unpinned pre-send re-certification")
    cell_entries = prior.get("recertify_reported_cell_error", [])
    cell_pins = {entry["run_id"]: entry for entry in cell_entries}
    if (
        len(cell_pins) != len(cell_entries)
        or not cell_pins.keys() <= pins.keys()
        or cell_pins.keys() & set(recertify)
    ):
        raise ValueError("duplicate, overlapping or unpinned cell-error re-certification")
    reasoning_entries = prior.get("recertify_reasoning_recovery", [])
    reasoning_pins = {entry["run_id"]: entry for entry in reasoning_entries}
    if (
        len(reasoning_pins) != len(reasoning_entries)
        or not reasoning_pins.keys() <= pins.keys()
        or reasoning_pins.keys() & (set(recertify) | cell_pins.keys())
    ):
        raise ValueError("duplicate, overlapping or unpinned reasoning re-certification")
    reconnect_entries = prior.get("recertify_reconnect_chain", [])
    reconnect_pins = {entry["run_id"]: entry for entry in reconnect_entries}
    if (
        len(reconnect_pins) != len(reconnect_entries)
        or not reconnect_pins.keys() <= pins.keys()
        or reconnect_pins.keys() & (set(recertify) | cell_pins.keys() | reasoning_pins.keys())
    ):
        raise ValueError("duplicate, overlapping or unpinned reconnect-chain re-certification")
    rejection_entries = prior.get("recertify_delegation_rejection", [])
    rejection_pins = set(rejection_entries)
    if (
        len(rejection_pins) != len(rejection_entries)
        or not rejection_pins <= pins.keys()
        or rejection_pins
        & (set(recertify) | cell_pins.keys() | reasoning_pins.keys() | reconnect_pins.keys())
    ):
        raise ValueError("duplicate, overlapping or unpinned delegation re-certification")
    infrastructure = prior.get("infrastructure_retries", [])
    infrastructure_pins = {entry["run_id"]: entry for entry in infrastructure}
    if (
        len(infrastructure_pins) != len(infrastructure)
        or len({entry["trial_key"] for entry in infrastructure}) != len(infrastructure)
        or not infrastructure_pins.keys() <= pins.keys()
        or infrastructure_pins.keys()
        & (set(recertify) | cell_pins.keys() | reasoning_pins.keys()
           | reconnect_pins.keys() | rejection_pins)
    ):
        raise ValueError("duplicate, overlapping or unpinned infrastructure interruption")
    deadline_entries = prior.get("deadline_retries", [])
    deadline_pins = {entry["run_id"]: entry for entry in deadline_entries}
    if (
        len(deadline_pins) != len(deadline_entries)
        or len({entry["trial_key"] for entry in deadline_entries}) != len(deadline_entries)
        or not deadline_pins.keys() <= pins.keys()
        or deadline_pins.keys() & (
            set(recertify) | cell_pins.keys() | reasoning_pins.keys()
            | reconnect_pins.keys() | rejection_pins | infrastructure_pins.keys()
        )
    ):
        raise ValueError("duplicate, overlapping or unpinned deadline retry")
    historical_pins = {**cell_pins, **reasoning_pins, **reconnect_pins}
    expected = {_trial_key(t) for t in trial_plan(config, "all")}
    seen: set[str] = set()
    effective = []
    for run in runs:
        pin = pins.get(run["run_id"])
        if pin is not None and (
            hashlib.sha256(json.dumps(run, sort_keys=True, allow_nan=False).encode()).hexdigest()
            != pin["record_sha256"]
            or run["prereg_commit"] != pin["prereg_commit"]
            or run["cohort"] != pin["cohort"]
        ):
            raise ValueError("pinned Codex attempt identity or record drift")
        if (
            run["trial_key"] != _trial_key(run)
            or run["trial_key"] not in expected
            or run["run_id"] in seen
            or (pin is None and run["cohort"] != config["prereg_id"])
            or (pin is None and run["prereg_commit"] != commit)
            or run["model"] != config["models"][run["model_group"]]
        ):
            raise ValueError("unregistered or duplicated Codex attempt identity")
        seen.add(run["run_id"])
        work = session_directory(root, config, prior, run)
        if json.loads((work / "record.json").read_text()) != run:
            raise ValueError("register and retained attempt disagree")
        expected_artifacts = {str(path.relative_to(root)) for path in retained_artifact_paths(work)}
        if set(run["artifacts"]) != expected_artifacts:
            raise ValueError(
                "retained artifact inventory is incomplete or contains unexpected files"
            )
        for name, checksum in run["artifacts"].items():
            path = root / name
            if (
                not path.resolve().is_relative_to(work.resolve())
                or not path.is_file()
                or digest(path) != checksum
            ):
                raise ValueError("deposited Codex artifact drift: " + name)
        presend_candidate = run["run_id"] in recertify
        cell_candidate = run["run_id"] in cell_pins
        reasoning_candidate = run["run_id"] in reasoning_pins
        reconnect_candidate = run["run_id"] in reconnect_pins
        rejection_candidate = run["run_id"] in rejection_pins
        candidate = (
            presend_candidate or cell_candidate or reasoning_candidate
            or reconnect_candidate or rejection_candidate
        )
        if presend_candidate and (
            run["status"] != "INVALID_TRACE"
            or run["phase"] != "ladder"
            or run["exit_code"] != 0
            or set(run.get("trace_errors", []))
            != {"dispatch inference did not complete", "dispatch inference coverage is incomplete"}
        ):
            raise ValueError("pinned attempt is not an eligible pre-send audit failure")
        if cell_candidate and (
            run["status"] != "INVALID_TRACE"
            or run["phase"] != "historical"
            or run["exit_code"] != 0
            or run.get("trace_errors", []) != ["code cell lacks a unique completed lifecycle"]
        ):
            raise ValueError("pinned attempt is not an eligible reported-cell audit failure")
        if reasoning_candidate and (
            run["status"] != "INVALID_TRACE"
            or run["phase"] != "historical"
            or run["arm"] != "L2"
            or run["exit_code"] != 0
            or run.get("trace_errors", [])
            != ["dispatch inference did not complete", "dispatch inference coverage is incomplete"]
        ):
            raise ValueError("pinned attempt is not an eligible retained-reasoning audit failure")
        if reconnect_candidate and (
            run["status"] != "INVALID_TRACE"
            or run["phase"] != "historical"
            or run["arm"] != "L2"
            or run["exit_code"] != 0
            or run.get("trace_errors", []) != [
                "CLI reports execution failure",
                "dispatch inference did not complete",
                "dispatch inference did not complete",
                "dispatch inference coverage is incomplete",
            ]
        ):
            raise ValueError("pinned attempt is not an eligible reconnect-chain audit failure")
        if rejection_candidate and (
            run["status"] != "INVALID_TRACE"
            or run["phase"] != "ladder"
            or run["arm"] != "L3"
            or run["exit_code"] != 0
            or run.get("trace_errors", [])
            != [
                "parent received an unverified specialist result",
                "parent specialist completions differ from registered roles/order",
            ]
        ):
            raise ValueError("pinned attempt is not an eligible delegation-rejection audit failure")
        row = {
            **run,
            "infrastructure_retry": None,
            "original_status": run["status"],
            "original_trace_errors": run.get("trace_errors", []),
            "trace_audit_revision": config["prereg_id"],
        }
        if run["run_id"] in infrastructure_pins:
            row["infrastructure_retry"] = authorize_interruption(
                root, config, run, infrastructure_pins[run["run_id"]]
            )
        if run["run_id"] in deadline_pins:
            row["deadline_retry"] = authorize_deadline_retry(
                root, config, run, deadline_pins[run["run_id"]]
            )
        if run["status"] == "VALID" or candidate:
            runtime = json.loads((work / "runtime.json").read_text())
            if runtime["model"] != run["model"] or runtime["arm"] != run["arm"]:
                raise ValueError("runtime and registered treatment differ")
            if runtime.get("historical", False) is not (run["phase"] == "historical"):
                raise ValueError("runtime historical tool scope differs from the registered phase")
            if config["paths"].get("tool_policy"):
                expected_policy = registered_policy(
                    root,
                    config["paths"]["tool_policy"],
                    run["model"],
                    run["arm"],
                    expected_id=config["execution"].get("tool_policy_id"),
                )
                if runtime.get("tool_policy") != expected_policy:
                    raise ValueError("runtime tool policy differs from registration")
            audit = audit_work(work, runtime)
            errors = audit["errors"] + audit_children(work, runtime)
            if errors:
                raise ValueError("Codex trace no longer validates: " + "; ".join(errors))
            row.update(
                trace_audit_errors=[],
                delegation_argument_rejections=(
                    len(rejected_delegation_tasks(work)) if run["arm"] == "L3" else 0
                ),
                dispatch_presend_recoveries=audit.get("dispatch_presend_recoveries"),
                dispatch_reasoning_recoveries=audit.get("dispatch_reasoning_recoveries", 0),
                dispatch_empty_receive_recoveries=audit.get("dispatch_empty_receive_recoveries", 0),
                dispatch_unreported_usage_inferences=audit.get(
                    "dispatch_unreported_usage_inferences", 0
                ),
                dispatch_failed_cells=audit.get("dispatch_failed_cells", 0),
            )
            if audit.get("dispatch_reconnect_diagnostics"):
                row["dispatch_reconnect_diagnostics"] = audit["dispatch_reconnect_diagnostics"]
                row["runtime_diagnostics"] = audit["runtime_diagnostics"]
            if candidate:
                certification = certify_answer(
                    work, runtime, json.loads((work / "schema.json").read_text())
                )
                if certification["status"] != "VALID":
                    raise ValueError("audit correction lacks complete certification")
                if presend_candidate:
                    if not certification.get("dispatch_presend_recoveries"):
                        raise ValueError("pre-send audit correction lacks a proved recovery")
                    validate_proposal(json.loads((work / "answer.json").read_text()))
                if cell_candidate:
                    if not certification.get("dispatch_failed_cells"):
                        raise ValueError("cell audit correction lacks a reported script error")
                if reasoning_candidate and not certification.get("dispatch_reasoning_recoveries"):
                    raise ValueError(
                        "reasoning audit correction lacks a proved native continuation"
                    )
                if reconnect_candidate and (
                    certification.get("dispatch_reasoning_recoveries") != 1
                    or certification.get("dispatch_empty_receive_recoveries") != 1
                    or certification.get("dispatch_presend_recoveries") != 0
                    or certification.get("dispatch_unreported_usage_inferences") != 2
                    or len(certification.get("dispatch_reconnect_diagnostics", [])) != 1
                ):
                    raise ValueError("reconnect correction lacks its complete two-link proof")
                if rejection_candidate:
                    if certification.get("delegation_argument_rejections") != 1:
                        raise ValueError(
                            "delegation audit correction lacks one proved task rejection"
                        )
                    validate_proposal(json.loads((work / "answer.json").read_text()))
                if cell_candidate or reasoning_candidate or reconnect_candidate:
                    projection, checksum = certified_historical_projection(
                        root,
                        config,
                        work,
                        historical_pins[run["run_id"]],
                    )
                    row.update(
                        decisions_path=projection,
                        artifacts={**run["artifacts"], projection: checksum},
                        audit_derived_artifacts={projection: checksum},
                    )
                for name in ("answer.json", "model_calls.jsonl", "schema.json"):
                    if str((work / name).relative_to(root)) not in run["artifacts"]:
                        raise ValueError("re-certified output is not in the original artifact pins")
                row.update(
                    status="VALID",
                    trace_audit_errors=[],
                    dispatch_presend_recoveries=certification.get("dispatch_presend_recoveries"),
                    dispatch_reasoning_recoveries=certification.get(
                        "dispatch_reasoning_recoveries", 0
                    ),
                    dispatch_empty_receive_recoveries=certification.get(
                        "dispatch_empty_receive_recoveries", 0
                    ),
                    dispatch_unreported_usage_inferences=certification.get(
                        "dispatch_unreported_usage_inferences", 0
                    ),
                    dispatch_failed_cells=certification.get("dispatch_failed_cells", 0),
                    proposal_path=str((work / "answer.json").relative_to(root)),
                    model_calls_path=str((work / "model_calls.jsonl").relative_to(root)),
                )
        effective.append(row)
    verify_replacement_records(effective, infrastructure)
    verify_deadline_replacements(effective, deadline_entries)
    return effective


def require_accounted_sessions(
    root: Path, config: dict[str, Any], runs: list[dict[str, Any]]
) -> None:
    """Stop restarts/final registration when a session escaped its ledger append.

    Call under the launcher lock before creating work. Read-only progress may
    still inspect an active trial; it must not silently dispose of an orphan.
    """
    from codex_carry_forward import load_carry_forward, session_directory, session_roots

    prior = load_carry_forward(root, config)
    expected = {session_directory(root, config, prior, row) for row in runs}
    if len(expected) != len(runs) or len({row["run_id"] for row in runs}) != len(runs):
        raise ValueError("registered session paths are missing, foreign or ambiguous")
    observed = {
        path for sessions in session_roots(root, config, prior) if sessions.exists()
        for path in sessions.iterdir() if path.is_dir() or path.is_symlink()
    }
    unknown = observed - expected
    if unknown:
        raise ValueError(
            "unregistered session directories require reconciliation: "
            + ", ".join(sorted(path.name for path in unknown))
        )


def main() -> int:
    import fcntl
    import yaml
    from codex_infrastructure_audit import replacement_context
    from codex_deadline_amendment import deadline_replacement_context

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--phase", choices=["all", "ladder", "fault", "historical"], default="all")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--arm", choices=["L0", "L1", "L2", "L3"])
    parser.add_argument("--model-group", choices=["primary", "secondary"])
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    config = yaml.safe_load(args.config.read_text())
    if config["execution"]["harness"] != "Codex CLI" or config["models"] == {}:
        raise ValueError("this launcher accepts only the registered Codex cohort")
    trials = [
        t
        for t in trial_plan(config, args.phase)
        if (not args.arm or t["arm"] == args.arm)
        and (not args.model_group or t["model_group"] == args.model_group)
    ]
    register = ROOT / config["paths"]["results"] / "run_register.jsonl"
    if not args.run:
        print(json.dumps({"mode": "PLAN", "trials": trials, "planned": len(trials)}, indent=2))
        return 0
    commit = check_frozen_protocol(
        ROOT, ROOT / config["paths"]["protocol_inventory"], config["execution"]["requires_tag"]
    )
    require_config_member(ROOT, ROOT / config["paths"]["protocol_inventory"], args.config)
    version = subprocess.run(
        ["codex", "--version"], capture_output=True, text=True, check=True
    ).stdout.strip()
    if version != "codex-cli " + config["execution"]["cli_version"]:
        raise ValueError("Codex CLI differs from registration")
    register.parent.mkdir(parents=True, exist_ok=True)
    with (register.parent / "execution.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        raw = read_jsonl(register) if register.exists() else []
        require_accounted_sessions(ROOT, config, raw)
        previous = validated_runs(ROOT, config, raw, commit)
        completed = {r["trial_key"] for r in previous if r["status"] == "VALID"}
        pending = [t for t in trials if _trial_key(t) not in completed]
        for trial in pending[: args.limit]:
            require_accounted_sessions(ROOT, config, previous)
            gate_previous, replacement = replacement_context(trial, previous)
            gate_previous, deadline_replacement = deadline_replacement_context(trial, gate_previous)
            blocker = trial_blocker(
                trial, gate_previous, config["execution"]["maximum_schema_retries"], True, True
            )
            if blocker:
                print(_trial_key(trial) + " BLOCKED: " + blocker, flush=True)
                return 2
            check_frozen_protocol(
                ROOT,
                ROOT / config["paths"]["protocol_inventory"],
                config["execution"]["requires_tag"],
            )
            require_config_member(ROOT, ROOT / config["paths"]["protocol_inventory"], args.config)
            record = run_one(
                config, trial, commit, replacement=replacement,
                deadline_replacement=deadline_replacement,
            )
            with register.open("a") as stream:
                stream.write(json.dumps(record, sort_keys=True) + "\n")
                stream.flush()
            previous.append(record)
            print(
                json.dumps(
                    {
                        k: record.get(k)
                        for k in ["trial_key", "run_id", "status", "thread_id", "trace_errors"]
                    }
                ),
                flush=True,
            )
            if record["status"] != "VALID":
                return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
