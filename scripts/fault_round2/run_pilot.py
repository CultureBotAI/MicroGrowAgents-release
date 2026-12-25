"""Run the second fault round's pilot: one trial of every scorable case and arm per model (#1962).

Without ``--launch`` this prints the trials still to run and calls nothing. With it, each
trial is one fresh Claude Code session on the gateway route (``gateway_runtime``), kept
under ``--results`` (outside the repository) with one line per trial in
``register.jsonl``. A slot that has a line never runs again, unless no model call was made
(the service blocked the session, or the launcher failed before it) or the line is
INVALID_OUTPUT and the slot has not had the registered policy's one fresh retry (#2009). The batch stops at the spend cap, at the
first harness failure, at a session off the declared route and after two timeouts in a row
(read from the register); a refusal is an outcome and does not stop it. The drift case is
held, not launched, until the owner approves its altered cell, and so is every model and arm
the owner holds in ``held_cells.json``. It refuses to start while another batch holds the results folder, or when a session
folder has no line in the register.

The pilot is exploratory: nothing is registered, and its answers are not pooled with a
registered round. The address and token of the gateway come from the environment
(``MGA_GATEWAY_BASE_URL``, ``MGA_GATEWAY_TOKEN``).

Usage:
    uv run python scripts/fault_round2/run_pilot.py --results DIR
    uv run python scripts/fault_round2/run_pilot.py --results DIR --launch --spend-cap-usd 5 \
        --model claude-sonnet-4-5 --arm L2 --limit 1
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import fcntl
import json
import os
import random
import shutil
import signal
import sys
import tempfile
import time
import uuid
from collections.abc import Collection, Iterator
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import gateway_runtime  # noqa: E402
from fault_outcome_v2 import fault_outcome_v2  # noqa: E402
from microgrowagents.analysis.agentic_evidence import verify_bundle  # noqa: E402
from run_claude_program import _session_cost, post_session_rule  # noqa: E402

DATA = ROOT / "provenance/fault_round2"
#: Statuses after which the batch stops so that the harness is looked at.
HARNESS_FAILURES = frozenset({"INVALID_TRACE", "MODEL_ERROR", "LAUNCHER_ERROR"})
#: No model call was made (the service blocked the session, or the launcher failed before
#: the session started); the slot stays open.
UNSETTLED = frozenset({"BLOCKED_SERVICE", "NOT_STARTED"})
#: The one status the registered policy lets a slot run again after a model call (#2009).
RETRIED = "INVALID_OUTPUT"
SLOT = ("model", "case", "arm", "replicate")


def load_set() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """The tracked cases, subject texts and answer schema, checked against their manifest."""
    manifest = json.loads((DATA / "set_manifest.json").read_text())
    for name, row in manifest["files"].items():
        path = ROOT / row.get("tracked_at", f"provenance/fault_round2/{name}")
        if gateway_runtime.sha256(path) != row["tracked_sha256"]:
            raise ValueError(f"{name} differs from the set manifest")
    return (
        json.loads((DATA / "faults_v2.json").read_text()),
        json.loads((DATA / "subject_texts.json").read_text()),
        json.loads((DATA / "answer_schema.json").read_text()),
    )


def slot_of(trial: dict[str, Any]) -> tuple[Any, ...]:
    """The identity of a trial slot."""
    return tuple(trial.get(name) for name in SLOT)


def pilot_plan(
    faults: dict[str, Any], *, replicates: int = 1, seed: int | None = None
) -> list[dict[str, Any]]:
    """Every scorable case and arm once per model, one model after the other, in a seeded order."""
    if seed is None:
        seed = gateway_runtime.tracked_route()["execution"]["plan_seed"]
    plan: list[dict[str, Any]] = []
    for model in faults["models"]:
        slots = [
            {"model": model["id"], "case": case["id"], "arm": arm, "replicate": replicate}
            for case in faults["cases"]
            for arm in faults["arms"]
            if arm not in case.get("unscorable_arms", [])
            for replicate in range(replicates)
        ]
        random.Random(f"{seed}:{model['id']}").shuffle(slots)
        plan += slots
    return plan


def prepare(
    trial: dict[str, Any], work: Path, route: dict[str, Any]
) -> tuple[dict[str, Any], str, str, dict[str, Any], dict[str, str] | None]:
    """Build one trial's inputs: runtime, prompt, system text, schema and any evidence alteration."""
    faults, texts, schema = load_set()
    case = next(c for c in faults["cases"] if c["id"] == trial["case"])
    arm = trial["arm"]
    if arm not in faults["arms"] or arm in case.get("unscorable_arms", []):
        raise ValueError(f"{trial['case']} is not run at {arm}")
    if trial["model"] not in route["recorded_effort"]:
        raise ValueError("the route records no effort for " + trial["model"])
    execution = route["execution"]
    bundle = ROOT / execution["evidence"]
    problems = verify_bundle(bundle)
    if problems:
        raise ValueError("evidence integrity: " + "; ".join(problems))
    alteration = None
    if case.get("mutation") and arm != "L0":
        declared = drift_declaration()
        if declared.get("approved_by_owner") is not True:
            raise ValueError("the drift case's altered cell is not approved by the owner")
        if declared["case"] != case["id"] or declared["file"] != case["mutation"]["file"]:
            raise ValueError("the declared alteration is for another case or file")
        copied = work / "evidence"
        shutil.copytree(bundle, copied)
        alteration = gateway_runtime.apply_drift(copied, declared)
        bundle = copied
    # The task text ends with its "Observation:" heading; the first round appended the same JSON.
    prompt = texts["task"] + json.dumps(case["observation"], indent=2, sort_keys=True)
    base_system = work / "base_system.txt"
    base_system.write_text(texts["system"]["L2"])
    runtime = {
        "work": str(work),
        "bundle": str(bundle),
        "arm": arm,
        "model": trial["model"],
        "cli_version": gateway_runtime.load_policy(route)["binary"]["version"],
        "effort": route["recorded_effort"][trial["model"]],
        "effort_flag": next(m["effort_flag"] for m in faults["models"] if m["id"] == trial["model"]),
        "max_calls": execution["max_evidence_calls"],
        "deadline": time.time() + execution["timeout_seconds"],
        "budget_path": str(work / "evidence_call_budget.txt"),
        "historical": False,
        "allow_drift": alteration is not None,
        "agents_path": str(ROOT / execution["agents"]),
        # A specialist is an L2 session: it gets the L2 system text and its role's prompt.
        "base_system": str(base_system),
        "root_input": str(work / "input.txt"),
    }
    return runtime, prompt, texts["system"][arm], schema, alteration


def run_trial(
    trial: dict[str, Any],
    results: Path,
    *,
    executable: str | Path,
    route: dict[str, Any] | None = None,
    run_id: str | None = None,
    attempt: int = 1,
) -> dict[str, Any]:
    """Run one trial in a fresh session folder under ``results`` and return its record.

    ``attempt`` is 2 for the fresh retry of a rejected report (#2009). It goes into the
    record before the record is written, so the register line and the record stay one
    object (#2012).
    """
    chosen = route if route is not None else gateway_runtime.tracked_route()
    url, token = gateway_runtime.route_from_environment()  # before anything is written
    faults, _, _ = load_set()
    case = next(c for c in faults["cases"] if c["id"] == trial["case"])
    run_id = run_id or str(uuid.uuid4())
    work = results / "sessions" / run_id
    (work / "config").mkdir(parents=True)
    gateway_runtime.write_json(work / "trial.json", trial)  # the slot, whatever happens next
    secret: Path | None = None
    try:
        runtime, prompt, system, schema, alteration = prepare(trial, work, chosen)
        runtime.update(
            executable=str(executable), claude_config_dir=str(work / "config"), route=chosen
        )
        if trial["arm"] == "L3":
            secret = Path(tempfile.mkdtemp(prefix="mga-gateway-"))
            descriptor = os.open(secret / "token", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "w") as stream:
                stream.write(token)
            runtime["token_file"] = str(secret / "token")
        record = gateway_runtime.run_model(work, runtime, prompt, system, schema)
    finally:
        if secret is not None:
            shutil.rmtree(secret, ignore_errors=True)
    record.update(
        {
            **trial,
            "run_id": run_id,
            "route_id": chosen["id"],
            "gateway_address": gateway_runtime.address_of(url),
            "set_manifest_sha256": gateway_runtime.sha256(DATA / "set_manifest.json"),
            "human_interventions": [],
            "work_path": str(work.relative_to(results)),
        }
    )
    if chosen.get(gateway_runtime.HEADERS_SETTING):
        record["route_request_headers"] = chosen[gateway_runtime.HEADERS_SETTING]
    accepts = (chosen.get(gateway_runtime.CUT_SETTING) or {}).get(trial["model"])
    if accepts is not None:
        # The route's id alone does not say whether a line was classified with the setting.
        record["route_accepts_output_cut"] = accepts
    if alteration is not None:
        record["evidence_alteration"] = alteration
    post_session_rule(record, work, max_calls=chosen["execution"]["max_evidence_calls"])
    record["cost_usd_reported"], record["sessions_without_cost"] = trial_cost(work)
    differing, unread = token_differences(work)
    record["sessions_with_output_token_difference"] = differing
    record["sessions_without_output_token_reading"] = unread
    record["output_cuts_accepted_in_trial"] = accepted_cuts_in_trial(work)
    held = gateway_runtime.scrub_token(work, token)
    cleaned = json.dumps(record)
    if token in cleaned:
        held.append("record.json")
        record = json.loads(cleaned.replace(token, gateway_runtime.TOKEN_REMOVED))
    if held:
        record["token_removed_from"] = held
        record["trace_errors"] = [
            *record.get("trace_errors", []),
            f"the gateway token was found in {len(held)} retained file(s) and removed",
        ]
        if record["status"] != "REFUSAL":
            record["status"] = "INVALID_TRACE"
    if record["status"] == "VALID":
        answer = json.loads((work / "answer.json").read_text())
        record["answer_path"] = str((work / "answer.json").relative_to(results))
        record["rule_outcome"] = fault_outcome_v2(answer, case, trial["arm"])
    record["artifacts"] = {
        str(path.relative_to(results)): gateway_runtime.sha256(path)
        for path in sorted(work.rglob("*"))
        if path.is_file()
        and path != work / "record.json"
        and path.relative_to(work).parts[0] not in {"evidence", "config"}
    }
    record["attempt"] = attempt
    gateway_runtime.write_json(work / "record.json", record)
    return record


def token_differences(work: Path) -> tuple[dict[str, int], int]:
    """Sessions of a trial whose reported output tokens differ from their recorded replies (#1996).

    Returns the difference per differing session ("session" for the trial's own, the role
    for a specialist) and the number of sessions that gave no reading. A fact for the
    line; it decides nothing.
    """
    differing: dict[str, int] = {}
    unread = 0
    sessions = {"session": work, **{path.name: path for path in sorted(work.glob("children/*")) if path.is_dir()}}
    for name, folder in sessions.items():
        found = gateway_runtime.output_token_difference(folder)
        if found is None:
            unread += 1
        elif found["difference"]:
            differing[name] = found["difference"]
    return differing, unread


def trial_cost(work: Path) -> tuple[float | None, int]:
    """What a trial's sessions reported, and how many of them reported nothing usable.

    Each session (the coordinator and every specialist folder) is read by the first
    round's cost rule: the largest finite, non-negative reported cost, or none.
    """
    if not work.exists():
        return None, 0
    sessions = [work, *sorted(path for path in work.glob("children/*") if path.is_dir())]
    costs = [_session_cost(session) for session in sessions]
    known = [cost for cost in costs if cost is not None]
    return (sum(known) if known else None), len(costs) - len(known)


def accepted_cuts_in_trial(work: Path) -> int:
    """How many cut replies the route accepted in a trial's sessions (#1963).

    Summed over the coordinator's stored record and every specialist's, as ``trial_cost``
    sums cost. A record that cannot be read counts nothing: it was not accepted. The
    count is of sessions' classifications, not of the trial's outcome: a later check (the
    route, the budget, the token search, a deadline) can still end the trial as something
    other than VALID, and the count stays. It says nothing about cuts on a route that
    does not declare the setting; those sessions are INVALID_OUTPUT with the feedback label.
    """
    total = 0
    for session in (work, *sorted(path for path in work.glob("children/*") if path.is_dir())):
        try:
            stored = json.loads((session / "record.json").read_text())
        except (OSError, ValueError):
            continue
        count = stored.get("output_cuts_accepted") if isinstance(stored, dict) else None
        if isinstance(count, int) and not isinstance(count, bool):
            total += count
    return total


def read_register(results: Path) -> list[dict[str, Any]]:
    """Every line of the pilot's register."""
    register = results / "register.jsonl"
    if not register.exists():
        return []
    return gateway_runtime.claude_runtime.read_jsonl(register)


def spend(rows: list[dict[str, Any]], route: dict[str, Any]) -> float:
    """Reported cost so far; each session that reported none counts as the route's assumed cost.

    A line written before ``sessions_without_cost`` existed counts as one silent session
    when it has no cost, and as none when it has one.
    """
    assumed = float(route["execution"]["unreported_cost_usd"])
    total = 0.0
    for row in rows:
        known = row.get("cost_usd_reported")
        silent = row.get("sessions_without_cost", 1 if known is None else 0)
        total += float(known or 0.0) + assumed * int(silent)
    return total


def output_retries(route: dict[str, Any]) -> int:
    """How many fresh retries the registered policy grants a slot classed INVALID_OUTPUT (#2009)."""
    return int(gateway_runtime.load_policy(route)["statuses"][RETRIED]["retries"])


def rejected_reports(rows: list[dict[str, Any]]) -> collections.Counter[tuple[Any, ...]]:
    """Per slot, how many of its lines are INVALID_OUTPUT."""
    return collections.Counter(slot_of(row) for row in rows if row.get("status") == RETRIED)


def pending(plan: list[dict[str, Any]], rows: list[dict[str, Any]], retries: int) -> list[dict[str, Any]]:
    """The planned trials whose slot has no settling line in the register.

    A line settles its slot unless no model call was made (``UNSETTLED``) or it is
    INVALID_OUTPUT and the slot still has one of the registered policy's ``retries`` left:
    one fresh session with identical input and no feedback (#2009). Every other status is
    final at its first line; a refusal is never retried.
    """
    rejected = rejected_reports(rows)
    settled = {slot_of(row) for row in rows if row.get("status") not in UNSETTLED | {RETRIED}}
    settled |= {slot for slot, count in rejected.items() if count > retries}
    return [trial for trial in plan if slot_of(trial) not in settled]


def retries_owed(plan: list[dict[str, Any]], rows: list[dict[str, Any]], retries: int) -> int:
    """Pending trials that are the fresh retry of a rejected report."""
    rejected = rejected_reports(rows)
    return sum(slot_of(trial) in rejected for trial in pending(plan, rows, retries))


def _without_token(text: str) -> str:
    """A message with the gateway token, if it is set and present, removed."""
    token = os.environ.get(gateway_runtime.KEY_ENV, "").strip()
    return text.replace(token, gateway_runtime.TOKEN_REMOVED) if token else text


def unfinished_line(
    results: Path, run_id: str, trial: dict[str, Any], status: str, token: str
) -> dict[str, Any]:
    """A register line for a session folder whose trial did not return a record.

    The folder, if there is one, is searched for the gateway token like any other.
    """
    work = results / "sessions" / run_id
    known, silent = (0.0, 0) if status == "NOT_STARTED" else trial_cost(work)
    line = {**trial, "run_id": run_id, "status": status, "human_interventions": [],
            "cost_usd_reported": known, "sessions_without_cost": silent,
            "output_cuts_accepted_in_trial": accepted_cuts_in_trial(work),
            "work_path": str(work.relative_to(results)) if work.exists() else None}
    if work.is_dir():  # #2004: the same two facts a returned record carries
        line["sessions_with_output_token_difference"], line["sessions_without_output_token_reading"] = (
            token_differences(work))
    try:
        line["session_status"] = json.loads((work / "record.json").read_text()).get("status")
    except (OSError, ValueError):
        line["session_status"] = None
    held = gateway_runtime.scrub_token(work, token) if work.is_dir() else []
    if held:
        line["token_removed_from"] = held
    return line


@contextlib.contextmanager
def batch_lock(results: Path) -> Iterator[None]:
    """One writer of the register at a time."""
    results.mkdir(parents=True, exist_ok=True)
    with (results / "batch.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("another batch is using this results folder") from exc
        yield


def drift_declaration() -> dict[str, Any]:
    """The tracked declaration of the one evidence cell the drift case alters."""
    declared: dict[str, Any] = json.loads((DATA / "drift_alteration.json").read_text())
    return declared


def held_cases(faults: dict[str, Any]) -> set[str]:
    """Cases the batch must not launch: the drift case unless the owner approved its cell."""
    declared = drift_declaration()
    if declared.get("approved_by_owner") is True:
        return set()
    return {case["id"] for case in faults["cases"] if case.get("mutation")}


def cell_holds() -> list[dict[str, Any]]:
    """The owner's holds on cells of the pilot, as declared in ``held_cells.json``."""
    declared: list[dict[str, Any]] = json.loads((DATA / "held_cells.json").read_text())["holds"]
    return declared


def held_cells(faults: dict[str, Any]) -> set[tuple[str, str]]:
    """The (model, arm) pairs the batch must not launch (#1994).

    A hold that names a model or an arm the set does not have is refused, so that a
    misspelling is not read as "nothing held".
    """
    models = {model["id"] for model in faults["models"]}
    cells: set[tuple[str, str]] = set()
    for hold in cell_holds():
        model, arm = hold.get("model"), hold.get("arm")
        if not isinstance(model, str) or not isinstance(arm, str) or model not in models or arm not in faults["arms"]:
            raise ValueError(f"a held cell names a model or an arm the set does not have: {model!r}, {arm!r}")
        cells.add((model, arm))
    return cells


def is_held(trial: dict[str, Any], held: set[str], cells: Collection[tuple[str, str]] = ()) -> bool:
    """Whether the batch must not launch a trial.

    Either the trial would serve the unapproved alteration (the L0 arm serves no evidence),
    or its model and arm are a cell the owner holds.
    """
    if (trial["model"], trial["arm"]) in cells:
        return True
    return trial["case"] in held and trial["arm"] != "L0"


def end_on_signal(number: int, frame: Any) -> None:
    """Leave through the normal exit path, so that the L3 token file is removed."""
    raise SystemExit(128 + number)


def check_preconditions(plan: list[dict[str, Any]], route: dict[str, Any]) -> str:
    """Fail before any trial, and before the register is touched, on what no trial could survive.

    Returns the gateway token, which the batch needs to search what it retains.
    """
    _, token = gateway_runtime.route_from_environment()
    gateway_runtime.load_policy(route)
    load_set()
    problems = verify_bundle(ROOT / route["execution"]["evidence"])
    if problems:
        raise ValueError("evidence integrity: " + "; ".join(problems))
    uncovered = sorted({trial["model"] for trial in plan} - set(route["recorded_effort"]))
    if uncovered:
        raise ValueError("the route records no effort for " + ", ".join(uncovered))
    return token


def record_unrecorded(results: Path) -> list[dict[str, Any]]:
    """Put every session folder that has no register line on the register as UNRECORDED.

    For a batch that was killed between a session and its register line. The slot comes
    from the folder's ``trial.json``; it then counts as run, at the assumed cost.
    """
    results = results.resolve()
    _, token = gateway_runtime.route_from_environment()  # the folders are searched for it
    lines = []
    with batch_lock(results):  # never beside a running batch, whose trial has no line yet
        rows = read_register(results)
        for name in unrecorded_sessions(results, rows):
            folder = results / name
            try:
                trial = json.loads((folder / "trial.json").read_text())
            except (OSError, ValueError):
                trial = dict.fromkeys(SLOT)  # the slot is unknown; the folder is still accounted for
            lines.append(unfinished_line(results, folder.name, trial, "UNRECORDED", token))
        with (results / "register.jsonl").open("a") as stream:
            for line in lines:
                stream.write(json.dumps(line, sort_keys=True) + "\n")
    return lines


def unrecorded_sessions(results: Path, rows: list[dict[str, Any]]) -> list[str]:
    """Session folders under ``results`` that no register line names."""
    recorded = {row.get("work_path") for row in rows}
    return sorted(
        str(path.relative_to(results))
        for path in (results / "sessions").glob("*")
        if str(path.relative_to(results)) not in recorded
    )


def run_batch(
    plan: list[dict[str, Any]],
    results: Path,
    *,
    executable: str | Path | None,
    limit: int,
    spend_cap_usd: float,
    route: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run up to ``limit`` pending trials in plan order; stop at the cap or a harness failure."""
    chosen = route if route is not None else gateway_runtime.tracked_route()
    results = results.resolve()
    if results == ROOT or ROOT in results.parents:
        raise ValueError("the results folder must be outside the repository")
    token = check_preconditions(plan, chosen)
    faults = load_set()[0]
    held, cells = held_cases(faults), held_cells(faults)
    retries = output_retries(chosen)
    ran: list[dict[str, Any]] = []
    stopped = None
    with batch_lock(results):
        rows = read_register(results)
        unrecorded = unrecorded_sessions(results, rows)
        if unrecorded:
            raise ValueError(
                "session folder with no register line (look at it, then --record-unrecorded): "
                + ", ".join(unrecorded)
            )
        while True:
            # Read again after every trial: a rejected report leaves its slot pending once.
            runnable = [t for t in pending(plan, rows, retries) if not is_held(t, held, cells)]
            if not runnable:  # held trials are counted in the summary and never launched
                break
            trial = runnable[0]
            if len(ran) >= limit:
                stopped = "limit reached"
                break
            if spend(rows, chosen) >= spend_cap_usd:
                stopped = "spend cap reached"
                break
            binary = executable or gateway_runtime.verify_binary(
                gateway_runtime.load_policy(chosen)
            )
            run_id = str(uuid.uuid4())
            attempt = 1 + rejected_reports(rows)[slot_of(trial)]
            try:
                record = run_trial(trial, results, executable=binary, route=chosen, run_id=run_id,
                                   attempt=attempt)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                # Once the session's record exists the model may have been called: the slot
                # is used and the folder stays on the register. Before that, nothing was
                # spent and the slot stays open. Either way the batch stops.
                started = (results / "sessions" / run_id / "record.json").exists()
                record = unfinished_line(
                    results, run_id, trial, "LAUNCHER_ERROR" if started else "NOT_STARTED", token
                )
                record["error"] = _without_token(f"{type(exc).__name__}: {exc}"[:1500])
                record["attempt"] = attempt
            with (results / "register.jsonl").open("a") as stream:
                stream.write(json.dumps(record, sort_keys=True) + "\n")
            rows.append(record)
            ran.append(record)
            if record["status"] in HARNESS_FAILURES:
                stopped = f"harness failure: {record['status']} in {record['work_path']}"
                break
            if record["status"] == "NOT_STARTED":
                stopped = f"launcher error before the session started: {record['error']}"
                break
            if record["status"] in UNSETTLED:
                stopped = f"service blocked: {record['work_path']}"
                break
            if record.get("route_errors"):
                stopped = f"off the declared route: {record['work_path']}"
                break
            # Read from the register, so that one trial per launch cannot hide the pattern.
            if [row.get("status") for row in rows[-2:]] == ["TIMEOUT", "TIMEOUT"]:
                stopped = "two timeouts in a row"
                break
    left = pending(plan, rows, retries)
    return {
        "ran": ran,
        "stopped": stopped,
        "spend_usd": round(spend(rows, chosen), 4),
        # Over the whole register: trials in which the route accepted a cut reply (#1963),
        # whatever their status, and those of them that ended VALID.
        "trials_with_accepted_cuts": sum(bool(row.get("output_cuts_accepted_in_trial")) for row in rows),
        "valid_trials_with_accepted_cuts": sum(
            bool(row.get("output_cuts_accepted_in_trial")) and row.get("status") == "VALID" for row in rows
        ),
        # Over the whole register: trials with a session that reports other output tokens
        # than its recorded replies hold (#1996). Recorded; no status depends on it.
        "trials_with_output_token_difference": sum(
            bool(row.get("sessions_with_output_token_difference")) for row in rows
        ),
        # #2005: a session without a result gives no reading; that is not a clean trial.
        "trials_without_output_token_reading": sum(
            bool(row.get("sessions_without_output_token_reading")) for row in rows
        ),
        # #2009: slots whose rejected report still has its fresh retry to come, and the
        # retries already run (lines of a second attempt).
        "output_retries_owed": retries_owed(plan, rows, retries),
        "output_retries_run": sum(int(row.get("attempt") or 1) > 1 for row in rows),
        "pending": len(left),
        "held": sum(is_held(trial, held, cells) for trial in left),
    }


def main(argv: list[str] | None = None) -> int:
    """Print the pending plan, or launch part of it."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--results", type=Path, required=True, help="outside the repository")
    parser.add_argument("--launch", action="store_true", help="make paid model calls")
    parser.add_argument("--limit", type=int, default=1, help="trials to run now (default 1)")
    parser.add_argument("--spend-cap-usd", type=float)
    parser.add_argument("--record-unrecorded", action="store_true",
                        help="put session folders that have no register line on the register")
    parser.add_argument("--model")
    parser.add_argument("--arm")
    parser.add_argument("--case")
    args = parser.parse_args(argv)
    faults, _, _ = load_set()
    plan = [
        trial
        for trial in pilot_plan(faults)
        if args.model in (None, trial["model"])
        and args.arm in (None, trial["arm"])
        and args.case in (None, trial["case"])
    ]
    route = gateway_runtime.tracked_route()
    if args.record_unrecorded:
        print(json.dumps(record_unrecorded(args.results), indent=1))
        return 0
    if not args.launch:
        rows = read_register(args.results.resolve())
        held, cells = held_cases(faults), held_cells(faults)
        retries = output_retries(route)
        left = pending(plan, rows, retries)
        runnable = [trial for trial in left if not is_held(trial, held, cells)]
        print(json.dumps({"planned": len(plan), "pending": len(left),
                          "output_retries_owed": retries_owed(plan, rows, retries),
                          "held": len(left) - len(runnable), "next": runnable[: args.limit],
                          "spend_usd": round(spend(rows, route), 4)}, indent=1))
        return 0
    if args.spend_cap_usd is None:
        parser.error("--launch needs --spend-cap-usd")
    for number in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, end_on_signal)
    found = run_batch(plan, args.results, executable=None, limit=args.limit,
                      spend_cap_usd=args.spend_cap_usd, route=route)
    summary = {
        **found,
        "ran": [
            {**{name: row[name] for name in SLOT}, "status": row["status"],
             "outcome": (row.get("rule_outcome") or {}).get("outcome"),
             "cost_usd_reported": row.get("cost_usd_reported"),
             "output_cuts_accepted_in_trial": row.get("output_cuts_accepted_in_trial"), "work_path": row["work_path"]}
            for row in found["ran"]
        ],
    }
    print(json.dumps(summary, indent=1))
    halted = ("harness failure", "service blocked", "two timeouts", "launcher error", "off the declared route")
    return 1 if (found["stopped"] or "").startswith(halted) else 0


if __name__ == "__main__":
    raise SystemExit(main())
