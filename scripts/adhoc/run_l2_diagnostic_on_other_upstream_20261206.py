"""Run one L2 trial of the second fault round's set on the gateway's other upstream id, as a diagnostic.

Purpose: on the declared route, replies of claude-sonnet-4-5 are now and then stopped at exactly 1,024 output
         tokens with stop reason max_tokens (#1963). The gateway lists a second id for the model, served by another
         provider. This script runs ONE single-session (L2) trial with that id, to learn whether the stop also
         happens there. It reuses the pilot runner's own trial function unchanged; the only difference is the
         model id the session is started with, set here after the runner has built the trial's inputs.
         It is a diagnostic, not a pilot trial: it writes no register line, takes no batch lock and counts
         against no spend cap, and its result is never scored. It refuses a case the batch holds and a results
         folder that a pilot batch has used.
         A one-word probe on 2026-12-06 showed that this id returns no request id, so the registered session audit
         cannot certify a session on it. The script therefore offers no L3: a specialist that is not certified
         returns no answer to its coordinator.
         What the one session of 2026-12-06 gave: status MODEL_ERROR, with two audit errors (the missing ids, and
         the record Claude Code writes for an API error). Five requests were answered; the sixth came back with an
         invalid-request error saying max_tokens must exceed the thinking budget, although it was sent as the
         others were.
Inputs:  MGA_GATEWAY_BASE_URL and MGA_GATEWAY_TOKEN in the environment (the token is never printed or written).
         --results DIR, outside the repository and not a pilot's results folder. --case ID, a case of the set that
         is run at L2. --model ID of the set and --gateway-model ID, given together (default: claude-sonnet-4-5
         and amazon/claude-sonnet-4-5).
Outputs: DIR/sessions/<run id>/ as the pilot runner writes it (its record names the set's model id; the id called
         is added as diagnostic_gateway_model; the session of 2026-12-06 predates that field), and a summary on
         stdout: the status, the audit's error texts, and totals over the replies (how many, their stop reasons,
         how many were cut, the largest), with API-error records counted apart. No answer text.
         Exit 0 when the session ran (1 if its folder could not be searched for the token afterwards); the summary
         says whether a reply was cut or a request was refused.
         --summarize RUN_ID prints the summary of a session already on disk and calls no model.
Serves:  issue #1963. Date: 2026-12-06.
Usage:   MGA_GATEWAY_BASE_URL=... MGA_GATEWAY_TOKEN=... uv run python \
             scripts/adhoc/run_l2_diagnostic_on_other_upstream_20261206.py --results DIR --case CASE_ID
"""

from __future__ import annotations

import argparse
import copy
import json
import signal
import sys
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(ROOT / "scripts/fault_round2"))
import gateway_runtime  # noqa: E402
import run_pilot  # noqa: E402
from claude_session_audit import SYNTHETIC_MODEL  # noqa: E402

CUT_AT = 1024
ROUTE_ID = "claude-code-gateway-diagnostic-other-upstream-v0"
DEFAULT_IDS = ("claude-sonnet-4-5", "amazon/claude-sonnet-4-5")


def assistant_records(native: Path) -> list[dict[str, Any]]:
    """The assistant records of a session's transcript."""
    records = [json.loads(line) for line in native.read_text().splitlines() if line.strip()]
    return [record for record in records if record.get("type") == "assistant"]


def is_api_error(record: dict[str, Any]) -> bool:
    """Whether Claude Code wrote the record itself (an API error), as the registered audit tells it."""
    return (record.get("message") or {}).get("model") == SYNTHETIC_MODEL


def reply_facts(native: Path) -> list[dict[str, Any]]:
    """Per model reply of a session's transcript: its id prefix, stop reason, output tokens and block types.

    A record Claude Code wrote for an API error is not a reply and is left out.
    """
    replies: dict[str, dict[str, Any]] = {}
    for record in assistant_records(native):
        if is_api_error(record):
            continue
        message = record.get("message") or {}
        if not message.get("id"):
            continue  # counted apart in the summary
        reply = replies.setdefault(
            str(message.get("id")),
            {"id_prefix": str(message.get("id"))[:9], "request_id": record.get("requestId") is not None,
             "stop_reason": None, "output_tokens": 0, "blocks": []},
        )
        reply["stop_reason"] = message.get("stop_reason") or reply["stop_reason"]
        usage = message.get("usage") or {}
        reply["output_tokens"] = max(reply["output_tokens"], int(usage.get("output_tokens") or 0))
        reply["blocks"] += [block.get("type") for block in message.get("content") or [] if isinstance(block, dict)]
    return list(replies.values())


def summarize(record: dict[str, Any], work: Path) -> dict[str, Any]:
    """What the diagnostic is read for: the status, the audit's errors and whether a reply was cut."""
    native = work / "native.jsonl"
    replies = reply_facts(native) if native.exists() else []
    records = assistant_records(native) if native.exists() else []
    api_errors = sum(is_api_error(r) for r in records)
    unnamed = sum(not (r.get("message") or {}).get("id") for r in records if not is_api_error(r))

    def saved(name: str) -> dict[str, Any]:
        path = work / name
        found: dict[str, Any] = json.loads(path.read_text()) if path.exists() else {}
        return found

    cut = [r for r in replies if r["stop_reason"] == "max_tokens"]
    long_uncut = [r for r in replies
                  if r["stop_reason"] != "max_tokens" and "thinking" in r["blocks"] and r["output_tokens"] > CUT_AT]
    return {
        "run_id": record.get("run_id"),
        "case": record.get("case"),
        "gateway_model": record.get("diagnostic_gateway_model") or saved("runtime.json").get("model"),
        "status": record.get("status"),
        "trace_errors": record.get("trace_errors", []),
        "route_errors": record.get("route_errors", []),
        "cost_usd_reported": record.get("cost_usd_reported"),
        "api_error_records": api_errors,
        "terminal_reason": saved("cli_result.json").get("terminal_reason"),
        "records_without_message_id": unnamed,
        "replies": len(replies),
        "replies_with_request_id": sum(r["request_id"] for r in replies),
        "id_prefixes": sorted({r["id_prefix"] for r in replies}),
        "stop_reasons": dict(Counter(str(r["stop_reason"]) for r in replies)),
        "cut_replies": len(cut),
        "cut_reply_output_tokens": [r["output_tokens"] for r in cut],
        "uncut_replies_with_thinking_above_1024": len(long_uncut),
        "largest_reply_output_tokens": max((r["output_tokens"] for r in replies), default=0),
        "output_recovery_message": "Output token limit hit" in (work / "native.jsonl").read_text()
        if (work / "native.jsonl").exists() else None,
    }


def main(argv: list[str] | None = None) -> int:
    """Run the one diagnostic trial and print its summary."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--results", type=Path, required=True, help="outside the repository")
    parser.add_argument("--case", help="needed for a launch")
    parser.add_argument("--model", help="the set's model id; give it together with --gateway-model")
    parser.add_argument("--gateway-model", help="the id the session is started with")
    parser.add_argument("--summarize", metavar="RUN_ID", help="print the summary of a session already on disk; no model call")
    args = parser.parse_args(argv)
    results = args.results.resolve()
    if ROOT in results.parents or results == ROOT:
        parser.error("--results must be outside the repository")
    if args.summarize:
        work = results / "sessions" / args.summarize
        if not (work / "record.json").exists():
            parser.error("no record.json under that session folder: the trial did not finish, or the id is wrong")
        print(json.dumps(summarize(json.loads((work / "record.json").read_text()), work), indent=1))
        return 0
    if not args.case:
        parser.error("a launch needs --case")
    if (args.model is None) != (args.gateway_model is None):
        parser.error("give --model and --gateway-model together, or neither")
    if args.model is None:
        args.model, args.gateway_model = DEFAULT_IDS
    if (results / "register.jsonl").exists() or (results / "batch.lock").exists():
        parser.error("--results is a pilot's results folder; a diagnostic session there would stop its next batch")
    trial = {"model": args.model, "case": args.case, "arm": "L2", "replicate": 0}
    if run_pilot.is_held(trial, run_pilot.held_cases(run_pilot.load_set()[0])):
        parser.error("this case is held until the owner approves its altered cell")
    route = copy.deepcopy(gateway_runtime.tracked_route())
    route["id"] = ROUTE_ID
    route["diagnostic_gateway_model"] = {args.model: args.gateway_model}
    token = run_pilot.check_preconditions([trial], route)
    built = run_pilot.prepare

    def prepare_with_other_id(*positional: Any, **named: Any) -> Any:
        """The runner's inputs for the trial, with the session's model id replaced."""
        prepared = built(*positional, **named)
        prepared[0]["model"] = args.gateway_model
        return prepared

    binary = gateway_runtime.verify_binary(gateway_runtime.load_policy(route))
    run_id = str(uuid.uuid4())
    folder = results / "sessions" / run_id
    unsearched = False
    for number in (signal.SIGTERM, signal.SIGHUP):  # leave through the finally below, as the batch does
        signal.signal(number, run_pilot.end_on_signal)
    run_pilot.prepare = prepare_with_other_id  # type: ignore[assignment]
    try:
        record = run_pilot.run_trial(trial, results, executable=binary, route=route, run_id=run_id)
    finally:
        run_pilot.prepare = built  # type: ignore[assignment]
        # The runner searches the folder itself when it returns; a trial that raises has to be searched here.
        if folder.is_dir():
            try:
                gateway_runtime.scrub_token(folder, token)
            except OSError as exc:  # reported, so that the trial's own error is the one raised
                unsearched = True
                print(f"the session folder could not be searched for the token ({type(exc).__name__}); "
                      f"search it by hand: {folder}", file=sys.stderr)
    # The runner records the set's model id (the slot); the record also has to say which id was called.
    record["diagnostic_gateway_model"] = args.gateway_model
    gateway_runtime.write_json(results / record["work_path"] / "record.json", record)
    print(json.dumps(summarize(record, results / record["work_path"]), indent=1))
    return 1 if unsearched else 0


if __name__ == "__main__":
    raise SystemExit(main())
