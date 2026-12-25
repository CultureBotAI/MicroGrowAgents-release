"""Audit an explicit deadline-retry amendment without recertifying a failed attempt."""

from __future__ import annotations

from datetime import datetime
import hashlib
import json
from pathlib import Path
from typing import Any

from microgrowagents.analysis.agentic_evidence import digest


def _stamp(value: str) -> float:
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError("deadline amendment timestamp lacks a timezone")
    return parsed.timestamp()


def authorize_deadline_retry(
    root: Path, config: dict[str, Any], run: dict[str, Any], entry: dict[str, Any]
) -> dict[str, Any]:
    """Verify a named failed slot and pin unchanged inputs and execution budgets."""
    work = root / run["work_path"]
    runtime = json.loads((work / "runtime.json").read_text())
    registrations = {config["prereg_id"], *(a["id"] for a in config.get("amendments", []))}
    seconds = config["execution"]["timeout_seconds"]
    if (
        entry.get("owner_authorized") is not True
        or entry.get("prior_outcomes_inspected") is not True
        or entry["run_id"] != run["run_id"]
        or entry["trial_key"] != run["trial_key"]
        or entry["registration"] not in registrations
        or type(entry["maximum_replacement_attempts"]) is not int
        or entry["maximum_replacement_attempts"] != 1
        or run["status"] != "TIMEOUT"
        or run["phase"] != "ladder"
        or runtime.get("historical") is not False
        or runtime["model"] != run["model"]
        or runtime["arm"] != run["arm"]
        or runtime["effort"] != config["sampling"]["effort"]
        or runtime["cli_version"] != config["execution"]["cli_version"]
        or runtime["max_calls"] != config["execution"]["max_evidence_calls"]
        or run["shared_evidence_calls"] > runtime["max_calls"]
        or abs(runtime["deadline"] - _stamp(run["started_at"]) - seconds) > 5
        or _stamp(run["ended_at"]) < runtime["deadline"]
        or digest(work / "input.txt") != run["prompt_sha256"]
        or (work / "answer.json").exists()
    ):
        raise ValueError("deadline retry differs from its explicit pinned authorization")
    return {
        "run_id": run["run_id"],
        "trial_key": run["trial_key"],
        "registration": entry["registration"],
        "prompt_sha256": run["prompt_sha256"],
        "system_sha256": digest(work / "system.txt"),
        "schema_value_sha256": hashlib.sha256(
            json.dumps(json.loads((work / "schema.json").read_text()), sort_keys=True,
                       allow_nan=False).encode()
        ).hexdigest(),
        "timeout_seconds": seconds,
        "max_evidence_calls": runtime["max_calls"],
    }


def deadline_replacement_context(
    trial: dict[str, Any], previous: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Remove only the named timeout from the single fresh attempt's retry gate."""
    from run_program import _trial_key

    attempts = [row for row in previous if row["trial_key"] == _trial_key(trial)]
    if len(attempts) == 1 and attempts[0].get("deadline_retry"):
        source = attempts[0]
        return (
            [row for row in previous if row["run_id"] != source["run_id"]],
            source["deadline_retry"],
        )
    return previous, None


def verify_deadline_replacements(runs: list[dict[str, Any]], entries: list[dict[str, Any]]) -> None:
    """Reject hidden, unregistered or repeated replacements regardless of their result."""
    by_trial = {entry["trial_key"]: entry for entry in entries}
    for run in runs:
        if run.get("deadline_replacement") and run["trial_key"] not in by_trial:
            raise ValueError("unregistered deadline replacement")
    for entry in entries:
        replacements = [
            run for run in runs
            if run["trial_key"] == entry["trial_key"] and run["run_id"] != entry["run_id"]
        ]
        if len(replacements) > 1 or any(
            run.get("deadline_replacement") != {
                "source_run_id": entry["run_id"], "registration": entry["registration"]
            } for run in replacements
        ):
            raise ValueError("deadline replacement is unregistered or exceeds its single attempt")
