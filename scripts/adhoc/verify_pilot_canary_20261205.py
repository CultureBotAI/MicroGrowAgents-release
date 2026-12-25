"""Check the files one pilot trial left on disk, for the canary of the gateway-route runner.

Purpose: a canary is judged by what it wrote, not by the launcher's exit code. Given a results folder of
         scripts/fault_round2/run_pilot.py, this checks the newest (or a named) trial: its register line and record
         agree, the status is VALID, the stream's init shows the tools and (for the evidence arms) a connected
         evidence server, the native transcript and answer are on disk, the answer fits the schema, every request id
         carries the route's prefix, the evidence receipts exist, every listed artifact still has its digest, and no
         file holds the gateway token or its first or last 10 characters. For L3 it checks the three specialists the
         same way, that their server files do not name the token file, and that the token file is gone.
         Since #1963 it also checks the line against the route's cut setting: the line carries the route's id and
         the setting declared for its model, every reply stopped by max_tokens in the trial's transcripts was
         accepted (none reached the rule and was refused), the accepted cuts add up to the line's count, and every
         accepted session keeps what the registered rules called it. How many replies were cut is printed as a
         fact: a VALID trial without a cut shows only that nothing broke, not that the acceptance works.
         Calls no model. Prints no answer text.
Inputs:  --results DIR; --run RUN_ID (default: the last register line). MGA_GATEWAY_TOKEN in the environment.
Outputs: JSON on stdout: each check with pass or fail and a count or short fact; exit 1 if any check fails.
Serves:  issue #1962. Date: 2026-12-05.
Usage:   MGA_GATEWAY_TOKEN=... uv run python scripts/adhoc/verify_pilot_canary_20261205.py --results DIR
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(ROOT / "scripts/fault_round2"))
import claude_runtime  # noqa: E402
import gateway_runtime  # noqa: E402

ROLES = ("evidence-specialist", "genome-specialist", "audit-specialist")


def session_checks(work: Path, prefix: str, tools_expected: list[str], served: bool) -> dict[str, Any]:
    """Checks one session folder (a coordinator's or a specialist's) must pass."""
    record = json.loads((work / "record.json").read_text())
    stream = claude_runtime.read_jsonl(work / "stream.jsonl")
    init = next((e for e in stream if e.get("type") == "system" and e.get("subtype") == "init"), {})
    calls = claude_runtime.read_jsonl(work / "model_calls.jsonl") if (work / "model_calls.jsonl").exists() else []
    ids = [str(call.get("request_id")) for call in calls]
    servers = init.get("mcp_servers")
    return {
        "record_status_valid": (record.get("status") == "VALID", record.get("status")),
        "init_tools_as_registered": (sorted(init.get("tools") or []) == sorted(tools_expected), len(init.get("tools") or [])),
        "init_evidence_server": (servers == ([{"name": "evidence", "source": "dynamic", "status": "connected"}] if served else []), servers),
        "native_transcript_on_disk": ((work / "native.jsonl").exists() and (work / "native.jsonl").stat().st_size > 0,
                                      (work / "native.jsonl").stat().st_size if (work / "native.jsonl").exists() else 0),
        "request_ids_on_route": (bool(ids) and all(i.startswith(prefix) for i in ids), len(ids)),
        "one_model_billed": (sorted({str(call.get("model")) for call in calls}) == [record.get("model")], record.get("model")),
        "answer_on_disk": ((work / "answer.json").exists() and (work / "answer.json").stat().st_size > 2, None),
    }


def cut_replies(work: Path) -> int:
    """Replies in a session's native transcript that were stopped by ``max_tokens``."""
    stopped = set()
    for entry in claude_runtime.read_jsonl(work / "native.jsonl") if (work / "native.jsonl").exists() else []:
        message = entry.get("message")
        if entry.get("type") == "assistant" and isinstance(message, dict) and message.get("stop_reason") == "max_tokens":
            stopped.add(message.get("id"))
    return len(stopped)


def cut_checks(work: Path, row: dict[str, Any], route: dict[str, Any]) -> dict[str, tuple[bool, Any]]:
    """What the register line and the sessions' records say of cut replies, against the route's setting (#1963)."""
    declared = (route.get(gateway_runtime.CUT_SETTING) or {}).get(row["model"])
    folders = [work, *sorted(path for path in (work / "children").glob("*") if path.is_dir())]
    records = [json.loads((folder / "record.json").read_text()) for folder in folders if (folder / "record.json").exists()]
    cut = sum(cut_replies(folder) for folder in folders)
    accepted = sum(int(record.get("output_cuts_accepted") or 0) for record in records)
    refused = sum(bool(record.get("output_cut_not_accepted")) for record in records)
    kept = [record.get("registered_status") for record in records if record.get("output_cuts_accepted")]
    return {
        "line_carries_the_route_id": (row.get("route_id") == route["id"], row.get("route_id")),
        "line_carries_the_route_cut_setting": (row.get("route_accepts_output_cut") == declared, declared),
        "no_session_reports_other_output_tokens_than_it_recorded": (
            row.get("sessions_with_output_token_difference") == {}
            and row.get("sessions_without_output_token_reading") == 0,
            {"differing": row.get("sessions_with_output_token_difference"),
             "without_reading": row.get("sessions_without_output_token_reading")}),
        "line_carries_the_route_request_headers": (
            row.get("route_request_headers") == route.get(gateway_runtime.HEADERS_SETTING),
            route.get(gateway_runtime.HEADERS_SETTING)),
        "accepted_cuts_add_up_to_the_line": (row.get("output_cuts_accepted_in_trial") == accepted, accepted),
        "every_cut_reply_was_accepted": (cut == accepted if declared else accepted == 0, {"cut_replies": cut, "accepted": accepted}),
        "no_cut_was_refused_by_the_rule": (refused == 0, refused),
        "accepted_sessions_keep_the_registered_status": (
            all(isinstance(status, str) and status != "VALID" for status in kept), kept),
    }


def main() -> int:
    """Check one trial's files and print the result."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--run")
    args = parser.parse_args()
    token = os.environ.get(gateway_runtime.KEY_ENV, "")
    if len(token) < 20:
        raise SystemExit(f"{gateway_runtime.KEY_ENV} is needed for the token search")
    results = args.results.resolve()
    rows = claude_runtime.read_jsonl(results / "register.jsonl")
    row = rows[-1] if args.run is None else next(r for r in rows if r["run_id"] == args.run)
    work = results / row["work_path"]
    policy = gateway_runtime.load_policy()
    prefix = policy["route"]["request_id_prefix"]
    arm = row["arm"]
    record = json.loads((work / "record.json").read_text())
    checks: dict[str, tuple[bool, Any]] = {"register_line_equals_record": (row == record, None)}
    checks.update(session_checks(work, prefix, policy["allowed_tools"][arm], arm != "L0"))
    checks.update(cut_checks(work, row, policy["route"]))
    from jsonschema import ValidationError, validate
    try:
        validate(json.loads((work / "answer.json").read_text()), json.loads((work / "schema.json").read_text()))
        checks["answer_fits_schema"] = (True, None)
    except (OSError, ValueError, ValidationError) as error:
        checks["answer_fits_schema"] = (False, type(error).__name__)
    checks["rule_outcome_recorded"] = (isinstance((record.get("rule_outcome") or {}).get("outcome"), str),
                                       (record.get("rule_outcome") or {}).get("outcome"))
    checks["cost_reported"] = (isinstance(record.get("cost_usd_reported"), (int, float)), record.get("cost_usd_reported"))
    changed = [name for name, digest in record.get("artifacts", {}).items()
               if not (results / name).exists() or hashlib.sha256((results / name).read_bytes()).hexdigest() != digest]
    checks["artifacts_keep_their_digests"] = (bool(record.get("artifacts")) and not changed, len(record.get("artifacts", {})))
    if arm != "L0":
        receipts = claude_runtime.read_jsonl(work / "server_tool_calls.jsonl") if (work / "server_tool_calls.jsonl").exists() else []
        checks["evidence_receipts_on_disk"] = (len(receipts) > 0, len(receipts))
        budget = work / "evidence_call_budget.txt"
        checks["evidence_budget_within_limit"] = (budget.exists() and int(budget.read_text().strip() or 0) <= policy["route"]["execution"]["max_evidence_calls"],
                                                  budget.read_text().strip() if budget.exists() else None)
    if arm == "L3":
        for role in ROLES:
            child = work / "children" / role
            if not child.is_dir():
                checks[f"{role}: folder"] = (False, None)
                continue
            for name, value in session_checks(child, prefix, policy["allowed_tools"]["L3_child"], True).items():
                checks[f"{role}: {name}"] = value
            env = json.loads((child / "mcp.json").read_text())["mcpServers"]["evidence"]["env"]
            checks[f"{role}: server_file_does_not_name_the_token_file"] = (gateway_runtime.KEY_FILE_ENV not in env, None)
        env = json.loads((work / "mcp.json").read_text())["mcpServers"]["evidence"]["env"]
        named = env.get(gateway_runtime.KEY_FILE_ENV)
        checks["token_file_removed"] = (bool(named) and not Path(named).exists(), None)
    needles = {"whole": token.encode(), "first_10": token[:10].encode(), "last_10": token[-10:].encode()}
    held = dict.fromkeys(needles, 0)
    files = 0
    for path in work.rglob("*"):
        if path.is_file() and not path.is_symlink():
            files += 1
            data = path.read_bytes()
            for name, needle in needles.items():
                held[name] += needle in data
    checks["no_token_in_any_retained_file"] = (not any(held.values()), {"files_searched": files, **held})
    failed = [name for name, (ok, _) in checks.items() if not ok]
    print(json.dumps({"run_id": row["run_id"], "slot": [row[k] for k in ("model", "case", "arm", "replicate")],
                      "checks": {name: {"pass": bool(ok), "fact": fact} for name, (ok, fact) in checks.items()},
                      "failed": failed}, indent=1))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
