"""A CLI reconnect notice needs a complete independent recovery proof (#904)."""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone

import pytest

from tests.test_codex_cell_amendment import failed_account
from tests.test_codex_dispatch_audit import write_events
from tests.test_codex_provenance_registration import write_json
from tests.test_codex_reasoning_recovery import RECEIVE_RESET

pytest_plugins = ["tests.test_codex_provenance_registration"]


def chained_account(account):
    """Build a complete synthetic account with both recoveries and a CLI notice."""
    case = failed_account(account)
    _, _, _, work, raw, amendment, _ = case
    base = next((work / "trace").glob("*/manifest.json")).parent
    rows = [json.loads(line) for line in (base / "trace.jsonl").read_text().splitlines()]
    item = {
        "type": "reasoning",
        "id": "received-reason",
        "summary": [],
        "encrypted_content": "opaque-retained",
    }
    request = {
        "model": raw["model"],
        "input": [{"type": "message", "role": "user", "content": "probe"}],
    }
    write_json(base / "payloads/original-receive.json", request)
    write_json(
        base / rows[0]["payload"]["request_payload"]["path"],
        {**request, "input": request["input"] + [item]},
    )
    write_json(
        base / "payloads/partial-receive.json",
        {
            "response_id": None,
            "upstream_request_id": None,
            "token_usage": None,
            "output_items": [item],
        },
    )
    prefix = []
    for key, partial in (
        ("reasoning-retry", {"path": "payloads/partial-receive.json"}),
        ("empty-retry", None),
    ):
        started = copy.deepcopy(rows[0])
        started["payload"]["inference_call_id"] = key
        if partial:
            started["payload"]["request_payload"] = {"path": "payloads/original-receive.json"}
        failure = copy.deepcopy(started)
        failure["payload"] = {
            "type": "inference_failed",
            "inference_call_id": key,
            "error": RECEIVE_RESET,
            "upstream_request_id": None,
            "partial_response_payload": partial,
        }
        prefix += [started, failure]
    rows[:0] = prefix
    epoch = datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp()
    for index, row in enumerate(rows):
        row["seq"] = index + 1
        row["wall_time_unix_ms"] = int((epoch + index) * 1000)
        row["codex_turn_id"] = "turn-1"
    native = [json.loads(line) for line in (work / "native.jsonl").read_text().splitlines()]
    native.insert(2, {"type": "response_item", "payload": item})
    output = next(row for row in native if row.get("payload", {}).get("type") == "custom_tool_call")
    output["payload"]["id"] = "retained-output"
    usage = next(row for row in native if row["type"] == "token_usage_record")
    native.remove(usage)
    native.insert(native.index(output) + 1, usage)
    for index, row in enumerate(native):
        seconds = index - 1 if index < native.index(output) else index + 2
        row["timestamp"] = datetime.fromtimestamp(epoch + seconds, timezone.utc).isoformat()
    output["timestamp"] = "2026-01-01T00:00:05.005000+00:00"
    response = rows[5]["payload"]
    write_json(
        base / response["response_payload"]["path"],
        {"response_id": response["response_id"], "output_items": [output["payload"]]},
    )
    stream = [json.loads(line) for line in (work / "stream.jsonl").read_text().splitlines()]
    stream.insert(1, {"type": "turn.started"})
    stream.insert(-2, {"type": "error", "message": f"Reconnecting... 2/5 ({RECEIVE_RESET})"})
    write_events(base, rows)
    for name, values in (("stream.jsonl", stream), ("native.jsonl", native)):
        (work / name).write_text("".join(json.dumps(row) + "\n" for row in values))
    raw["trace_errors"] = [
        "CLI reports execution failure",
        "dispatch inference did not complete",
        "dispatch inference did not complete",
        "dispatch inference coverage is incomplete",
    ]
    amendment["recertify_reconnect_chain"] = amendment.pop("recertify_reported_cell_error")
    return case


@pytest.mark.parametrize(
    "change",
    [
        None,
        "unproved_message",
        "wrong_retry_number",
        "duplicate_notice",
        "terminal_failure",
        "after_completion",
        "after_final",
        "missing_trace",
        "different_request",
        "native_output_changed",
    ],
)
def test_only_independently_proved_cli_notices_are_nonterminal(account, change):
    from run_codex_program import audit_work

    _, _, _, work, _, _, _ = chained_account(account)
    stream_path = work / "stream.jsonl"
    stream = [json.loads(line) for line in stream_path.read_text().splitlines()]
    notice = next(row for row in stream if row["type"] == "error")
    if change == "unproved_message":
        notice["message"] = "unrelated execution failure"
    elif change == "wrong_retry_number":
        notice["message"] = notice["message"].replace("2/5", "3/5")
    elif change == "duplicate_notice":
        stream.insert(stream.index(notice), copy.deepcopy(notice))
    elif change == "terminal_failure":
        stream.insert(-1, {"type": "turn.failed", "error": {"message": "failure"}})
    elif change == "after_completion":
        stream.remove(notice)
        stream.append(notice)
    elif change == "after_final":
        stream.remove(notice)
        stream.insert(-1, notice)
    elif change == "missing_trace":
        next((work / "trace").glob("*/manifest.json")).unlink()
    elif change == "different_request":
        path = next((work / "trace").glob("*/payloads/original-receive.json"))
        value = json.loads(path.read_text())
        value["input"][0]["content"] = "changed prompt"
        write_json(path, value)
    elif change == "native_output_changed":
        path = work / "native.jsonl"
        path.write_text(path.read_text().replace('"id": "retained-output"', '"id": "different"'))
    stream_path.write_text("".join(json.dumps(row) + "\n" for row in stream))
    result = audit_work(work, json.loads((work / "runtime.json").read_text()))
    assert bool(result["errors"]) == (change is not None)
    if change is None:
        assert result["dispatch_unreported_usage_inferences"] == 2
        assert result["dispatch_reconnect_diagnostics"] == [notice["message"]]
