"""Recovered receive chains retain every request and native join (#904)."""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone

import pytest

from tests.test_codex_dispatch_audit import write_events
from tests.test_codex_empty_receive import empty_receive_bundle
from tests.test_codex_reasoning_recovery import RECEIVE_RESET


def chained_receive_bundle(tmp_path, incremental=False):
    """A retained reasoning continuation followed by an unchanged empty retry."""
    base, rows, stream, native, start = empty_receive_bundle(tmp_path, incremental)
    item = {
        "type": "reasoning",
        "id": "retained-reason",
        "summary": [],
        "encrypted_content": "opaque-retained-bytes",
    }
    request_path = base / rows[start]["payload"]["request_payload"]["path"]
    request = json.loads(request_path.read_text())
    original_path = base / "payloads/original-reasoning-request.json"
    original_path.write_text(json.dumps(request))
    for event in (rows[start], rows[start + 2]):
        path = base / event["payload"]["request_payload"]["path"]
        value = json.loads(path.read_text())
        value["input"].append(copy.deepcopy(item))
        path.write_text(json.dumps(value))
    partial = {
        "response_id": None,
        "upstream_request_id": None,
        "token_usage": None,
        "output_items": [item],
    }
    (base / "payloads/partial-reasoning.json").write_text(json.dumps(partial))
    first = copy.deepcopy(rows[start])
    first["payload"].update(
        inference_call_id="received-reasoning",
        request_payload={"path": "payloads/original-reasoning-request.json"},
    )
    failed = copy.deepcopy(rows[start + 1])
    failed["payload"].update(
        inference_call_id="received-reasoning",
        partial_response_payload={"path": "payloads/partial-reasoning.json"},
    )
    epoch = int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
    first["wall_time_unix_ms"] = epoch + (1250 if incremental else 0)
    failed["wall_time_unix_ms"] = epoch + 1500
    rows[start:start] = [first, failed]
    output_index = next(
        i
        for i, row in enumerate(native)
        if row.get("payload", {}).get("id") == "retained-call-item"
    )
    native.insert(
        output_index,
        {"type": "response_item", "payload": item, "timestamp": "2026-01-01T00:00:01.400000+00:00"},
    )
    stream.insert(-2, {"type": "error", "message": f"Reconnecting... 2/5 ({RECEIVE_RESET})"})
    return base, rows, stream, native, start


@pytest.mark.parametrize("incremental", [False, True])
@pytest.mark.parametrize(
    "change",
    [
        None,
        "last_input",
        "middle_input",
        "metadata",
        "partial_changed",
        "native_reasoning_missing",
        "native_extra",
        "usage_missing",
        "cancelled",
        "different_error",
        "missing_terminal",
        "duplicate_failure",
        "intervening_event",
        "unknown_parent",
        "different_turn",
    ],
)
def test_each_reconnect_link_must_join_the_same_completed_native_account(
    tmp_path, incremental, change
):
    from codex_dispatch_audit import audit_dispatch

    base, rows, stream, native, start = chained_receive_bundle(tmp_path, incremental)
    if change in {"last_input", "middle_input", "metadata"}:
        index = start + (2 if change == "middle_input" else 4)
        path = base / rows[index]["payload"]["request_payload"]["path"]
        value = json.loads(path.read_text())
        if change == "metadata":
            value["client_metadata"]["session_id"] = "changed"
        else:
            value["input"].append({"type": "message", "role": "user", "content": "feedback"})
        path.write_text(json.dumps(value))
    elif change == "partial_changed":
        path = base / "payloads/partial-reasoning.json"
        value = json.loads(path.read_text())
        value["output_items"][0]["encrypted_content"] = "changed"
        path.write_text(json.dumps(value))
    elif change == "native_reasoning_missing":
        native[:] = [row for row in native if row.get("payload", {}).get("id") != "retained-reason"]
    elif change == "native_extra":
        index = next(
            i
            for i, row in enumerate(native)
            if row.get("payload", {}).get("id") == "retained-call-item"
        )
        native.insert(
            index,
            {
                "type": "response_item",
                "timestamp": native[index]["timestamp"],
                "payload": {"type": "message", "role": "user", "content": "feedback"},
            },
        )
    elif change == "usage_missing":
        native[:] = [
            row for row in native if row.get("payload", {}).get("response_id") != "response-1"
        ]
    elif change == "cancelled":
        rows[start + 3]["payload"]["type"] = "inference_cancelled"
    elif change == "different_error":
        rows[start + 3]["payload"]["error"] = "another failure"
    elif change == "missing_terminal":
        del rows[start + 5]
    elif change == "duplicate_failure":
        rows.insert(start + 4, copy.deepcopy(rows[start + 3]))
    elif change == "intervening_event":
        extra = copy.deepcopy(rows[start + 3])
        extra["payload"] = {"type": "protocol_event_observed"}
        rows.insert(start + 4, extra)
    elif change == "unknown_parent":
        path = base / "payloads/original-reasoning-request.json"
        value = json.loads(path.read_text())
        value["previous_response_id"] = "not-retained"
        path.write_text(json.dumps(value))
    elif change == "different_turn":
        rows[start + 4]["codex_turn_id"] = "another-turn"
    for index, row in enumerate(rows, 1):
        row["seq"] = index
    write_events(base, rows)
    result = audit_dispatch(tmp_path, stream, native, model="test-model", arm="L2")
    assert bool(result["errors"]) == (change is not None)
    if change is None:
        assert result["dispatch_reasoning_recoveries"] == 1
        assert result["dispatch_empty_receive_recoveries"] == 1
        assert result["dispatch_unreported_usage_inferences"] == 2


@pytest.mark.parametrize("after_usage", [False, True])
def test_native_flush_after_trace_completion_still_requires_the_usage_boundary(
    tmp_path, after_usage
):
    from codex_dispatch_audit import audit_dispatch

    base, rows, stream, native, start = empty_receive_bundle(tmp_path)
    output = next(row for row in native if row.get("payload", {}).get("id") == "retained-call-item")
    output["timestamp"] = "2026-01-01T00:00:0" + ("7" if after_usage else "5") + ".005000+00:00"
    for index, row in enumerate(rows, 1):
        row["seq"] = index
    write_events(base, rows)
    result = audit_dispatch(tmp_path, stream, native, model="test-model", arm="L2")
    assert bool(result["errors"]) == after_usage
    if not after_usage:
        assert result["dispatch_empty_receive_recoveries"] == 1
