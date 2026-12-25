"""A null trace payload alone cannot prove unchanged receive recovery (#882)."""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone

import pytest

from tests.test_codex_dispatch_audit import write_events
from tests.test_codex_reasoning_recovery import RECEIVE_RESET
from tests.test_codex_transport_recovery import reconnect_bundle


def empty_receive_bundle(tmp_path, incremental=False):
    """Retain an identical retry and its complete native output/usage window."""
    base, rows, stream, native = reconnect_bundle(tmp_path, incremental=incremental)
    start = 2 if incremental else 0
    epoch = datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp()
    for index, row in enumerate(rows):
        row["wall_time_unix_ms"] = int((epoch + index - start + 2) * 1000)
        row["codex_turn_id"] = "turn-1"
    rows[start + 1]["payload"]["error"] = RECEIVE_RESET
    output = next(row for row in native if row.get("payload", {}).get("type") == "custom_tool_call")
    output["payload"]["id"] = "retained-call-item"
    usage = next(row for row in native if row.get("payload", {}).get("response_id") == "response-1")
    native.remove(usage)
    native.insert(native.index(output) + 1, usage)
    for index, row in enumerate(native):
        seconds = index - native.index(output) + 5
        if index < native.index(output):
            seconds -= 3
        row["timestamp"] = datetime.fromtimestamp(epoch + seconds, timezone.utc).isoformat()
    completion = rows[start + 3]["payload"]
    (base / completion["response_payload"]["path"]).write_text(
        json.dumps({"response_id": "response-1", "output_items": [output["payload"]]})
    )
    return base, rows, stream, native, start


@pytest.mark.parametrize("incremental", [False, True])
@pytest.mark.parametrize(
    "change",
    [
        None,
        "partial_reference",
        "partial_field_missing",
        "upstream",
        "other_error",
        "cancelled",
        "different_input",
        "different_metadata",
        "different_tools",
        "unknown_parent",
        "missing_retry",
        "missing_completion",
        "duplicate_failure",
        "intervening_before_failure",
        "intervening_before_retry",
        "missing_trace_time",
        "backward_trace_time",
        "changed_turn",
        "missing_native_time",
        "naive_native_time",
        "native_context_change",
        "native_event_context",
        "native_unretained_reasoning",
        "native_changed_item",
        "native_duplicate_item",
        "native_early_item",
        "native_missing_usage",
        "native_duplicate_usage",
        "different_response_id",
        "missing_output_items",
    ],
)
def test_receive_recovery_requires_unchanged_input_and_complete_native_window(
    tmp_path, incremental, change
):
    from codex_dispatch_audit import audit_dispatch

    base, rows, stream, native, start = empty_receive_bundle(tmp_path, incremental)
    failed = rows[start + 1]["payload"]
    retry_path = base / rows[start + 2]["payload"]["request_payload"]["path"]
    output = next(row for row in native if row.get("payload", {}).get("id") == "retained-call-item")
    usage = next(row for row in native if row.get("payload", {}).get("response_id") == "response-1")
    if change == "partial_reference":
        (base / "payloads/partial.json").write_text('{"output_items":[]}')
        failed["partial_response_payload"] = {"path": "payloads/partial.json"}
    elif change == "partial_field_missing":
        del failed["partial_response_payload"]
    elif change == "upstream":
        failed["upstream_request_id"] = "acknowledged"
    elif change == "other_error":
        failed["error"] = "another receive failure"
    elif change == "cancelled":
        failed["type"] = "inference_cancelled"
    elif change in {"different_input", "different_metadata", "different_tools"}:
        value = json.loads(retry_path.read_text())
        if change == "different_input":
            value["input"].append({"type": "message", "role": "user", "content": "feedback"})
        elif change == "different_metadata":
            value["client_metadata"]["session_id"] = "different"
        else:
            value["tools"] = [{"type": "function", "name": "unregistered"}]
        retry_path.write_text(json.dumps(value))
    elif change == "unknown_parent":
        path = base / "payloads/failed.json"
        value = json.loads(path.read_text())
        value["previous_response_id"] = "not-retained"
        path.write_text(json.dumps(value))
    elif change == "missing_retry":
        del rows[start + 2]
    elif change == "missing_completion":
        del rows[start + 3]
    elif change == "duplicate_failure":
        rows.insert(start + 2, copy.deepcopy(rows[start + 1]))
    elif change in {"intervening_before_failure", "intervening_before_retry"}:
        event = copy.deepcopy(rows[start + 1])
        event["payload"] = {"type": "protocol_event_observed"}
        rows.insert(start + (1 if change.endswith("failure") else 2), event)
    elif change == "missing_trace_time":
        del rows[start]["wall_time_unix_ms"]
    elif change == "backward_trace_time":
        rows[start + 2]["wall_time_unix_ms"] = rows[start]["wall_time_unix_ms"] - 1
    elif change == "changed_turn":
        rows[start + 2]["codex_turn_id"] = "another-turn"
    elif change == "missing_native_time":
        del output["timestamp"]
    elif change == "naive_native_time":
        output["timestamp"] = output["timestamp"].replace("+00:00", "")
    elif change in {"native_context_change", "native_unretained_reasoning"}:
        extra = copy.deepcopy(output)
        extra["payload"] = (
            {"type": "message", "role": "user", "content": "extra context"}
            if change == "native_context_change"
            else {"type": "reasoning", "id": "unretained", "encrypted_content": "opaque"}
        )
        native.insert(native.index(output), extra)
    elif change == "native_event_context":
        extra = copy.deepcopy(output)
        extra.update(type="event_msg", payload={"type": "user_message", "message": "extra context"})
        native.insert(native.index(output), extra)
    elif change == "native_changed_item":
        output["payload"]["input"] = "changed code"
    elif change == "native_duplicate_item":
        native.insert(native.index(output), copy.deepcopy(output))
    elif change == "native_early_item":
        output["timestamp"] = output["timestamp"].replace("00:00:05", "00:00:03")
    elif change == "native_missing_usage":
        native.remove(usage)
    elif change == "native_duplicate_usage":
        native.append(copy.deepcopy(usage))
    elif change in {"different_response_id", "missing_output_items"}:
        path = base / rows[start + 3]["payload"]["response_payload"]["path"]
        value = json.loads(path.read_text())
        if change == "different_response_id":
            value["response_id"] = "another-response"
        else:
            del value["output_items"]
        path.write_text(json.dumps(value))
    for index, row in enumerate(rows, 1):
        row["seq"] = index
    write_events(base, rows)
    result = audit_dispatch(tmp_path, stream, native, model="test-model", arm="L2")
    assert bool(result["errors"]) == (change is not None)
    if change is None:
        assert result["dispatch_empty_receive_recoveries"] == 1
        assert result["dispatch_presend_recoveries"] == 0
        assert result["dispatch_reasoning_recoveries"] == 0
        assert result["dispatch_unreported_usage_inferences"] == 1
