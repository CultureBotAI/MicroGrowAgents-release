"""Verify pinned infrastructure interruptions without completing their results."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from codex_runtime import read_jsonl
from microgrowagents.analysis.agentic_evidence import digest


def _stamp(value: str) -> float:
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError("infrastructure interruption timestamp lacks a timezone")
    return parsed.timestamp()


def _pinned(root: Path, pin: dict[str, Any]) -> tuple[Path, dict[str, Any]]:
    path = root / pin["path"]
    if (
        not path.resolve().is_relative_to(root.resolve())
        or not path.is_file()
        or digest(path) != pin["sha256"]
    ):
        raise ValueError("infrastructure interruption evidence drift")
    return path, json.loads(path.read_text())


def _schema_hash(schema: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(schema, sort_keys=True, allow_nan=False).encode()).hexdigest()


def authorize_interruption(
    root: Path, config: dict[str, Any], run: dict[str, Any], entry: dict[str, Any]
) -> dict[str, Any]:
    """Verify a registered interruption and pin unchanged replacement inputs."""
    if entry.get("kind", "host_sleep") == "l3_audit_gate":
        from codex_delegation_audit import authorize_delegation_interruption

        return authorize_delegation_interruption(root, config, run, entry)
    if entry.get("kind", "host_sleep") != "host_sleep":
        raise ValueError("unregistered infrastructure interruption kind")
    work = root / run["work_path"]
    runtime = json.loads((work / "runtime.json").read_text())
    stop_path, stop = _pinned(root, entry["stop_receipt"])
    _, host = _pinned(root, entry["host_sleep"])
    registrations = {config["prereg_id"], *(a["id"] for a in config.get("amendments", []))}
    if (
        entry["run_id"] != run["run_id"]
        or entry["trial_key"] != run["trial_key"]
        or entry["registration"] not in registrations
        or type(entry["maximum_replacement_attempts"]) is not int
        or entry["maximum_replacement_attempts"] != 1
        or run["status"] != "INVALID_TRACE"
        or run["phase"] != "historical"
        or run["arm"] != "L2"
        or run["exit_code"] != 0
        or runtime.get("historical") is not True
        or runtime["model"] != run["model"]
        or runtime["arm"] != run["arm"]
        or stop_path.resolve().is_relative_to(work.resolve())
        or stop["run_id"] != run["run_id"]
        or stop["deadline"] != runtime["deadline"]
        or run.get("trace_errors")
        != [f"[Errno 2] No such file or directory: '{work / 'answer.json'}'"]
        or (work / "answer.json").exists()
    ):
        raise ValueError("infrastructure interruption is not the registered incomplete session")
    started = stop["original_started_record"]
    if (
        started["status"] != "STARTED"
        or any(started[key] != run[key] for key in ("started_at", "model", "prompt_sha256"))
        or digest(work / "input.txt") != run["prompt_sha256"]
        or run["shared_evidence_calls"] > config["execution"]["max_evidence_calls"]
    ):
        raise ValueError("infrastructure interruption input or scope differs")
    start, end, stopped = (
        _stamp(run["started_at"]),
        _stamp(run["ended_at"]),
        _stamp(stop["at_utc"]),
    )
    if not (start < runtime["deadline"] < stopped <= end) or not any(
        event["event"] == "Sleep" and start < _stamp(event["at_utc"]) < runtime["deadline"]
        for event in host["events"]
    ):
        raise ValueError(
            "infrastructure interruption lacks a sleep event before the expired deadline"
        )
    if any(row.get("type") == "turn.completed" for row in read_jsonl(work / "stream.jsonl")) or any(
        row.get("payload", {}).get("role") == "assistant"
        and row.get("payload", {}).get("channel") == "final"
        for row in read_jsonl(work / "native.jsonl")
    ):
        raise ValueError("infrastructure interruption already has a final response")
    data = (root / config["paths"]["results"] / "run_register.jsonl").read_bytes()
    offset = 0
    for line in data.splitlines(keepends=True):
        if json.loads(line)["run_id"] == run["run_id"]:
            break
        offset += len(line)
    else:
        raise ValueError("infrastructure interruption is absent from the ledger")
    if hashlib.sha256(data[:offset]).hexdigest() != stop["original_ledger_sha256"]:
        raise ValueError("infrastructure interruption stop receipt does not join its ledger prefix")
    return {
        "run_id": run["run_id"],
        "trial_key": run["trial_key"],
        "registration": entry["registration"],
        "prompt_sha256": run["prompt_sha256"],
        "system_sha256": digest(work / "system.txt"),
        "schema_value_sha256": _schema_hash(json.loads((work / "schema.json").read_text())),
    }


def replacement_context(
    trial: dict[str, Any], previous: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Remove only the proved interruption from the first replacement's retry gate."""
    from run_program import _trial_key

    attempts = [row for row in previous if row["trial_key"] == _trial_key(trial)]
    if len(attempts) == 1 and attempts[0].get("infrastructure_retry"):
        source = attempts[0]
        return (
            [row for row in previous if row["run_id"] != source["run_id"]],
            source["infrastructure_retry"],
        )
    return previous, None


def verify_replacement_input(
    authorization: dict[str, Any], prompt: str, system: str, schema: dict[str, Any]
) -> None:
    """Reject feedback or any changed instruction/schema before a replacement model call."""
    if (
        hashlib.sha256(prompt.encode()).hexdigest() != authorization["prompt_sha256"]
        or hashlib.sha256(system.encode()).hexdigest() != authorization["system_sha256"]
        or _schema_hash(schema) != authorization["schema_value_sha256"]
    ):
        raise ValueError("registered infrastructure replacement input drift")


def verify_replacement_records(runs: list[dict[str, Any]], entries: list[dict[str, Any]]) -> None:
    """Keep replacement identity explicit and cap the exception at one fresh attempt."""
    by_trial = {entry["trial_key"]: entry for entry in entries}
    for run in runs:
        if run.get("infrastructure_replacement") and run["trial_key"] not in by_trial:
            raise ValueError("unregistered infrastructure replacement")
    for entry in entries:
        replacements = [
            run
            for run in runs
            if run["trial_key"] == entry["trial_key"] and run["run_id"] != entry["run_id"]
        ]
        if len(replacements) > 1 or any(
            run.get("infrastructure_replacement")
            != {"source_run_id": entry["run_id"], "registration": entry["registration"]}
            for run in replacements
        ):
            raise ValueError(
                "infrastructure replacement is unregistered or exceeds its single attempt"
            )
