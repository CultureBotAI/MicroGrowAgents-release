"""Regression for #875: certify only a proved retained reasoning continuation."""

from __future__ import annotations

import copy
import json

import pytest

from tests.test_codex_dispatch_audit import write_events
from tests.test_codex_transport_recovery import reconnect_bundle

RECEIVE_RESET = (
    "stream disconnected before completion: WebSocket protocol error: "
    "Connection reset without closing handshake"
)


def reasoning_bundle(tmp_path, incremental):
    base, rows, stream, native = reconnect_bundle(tmp_path, incremental=incremental)
    start = 2 if incremental else 0
    failed = rows[start + 1]["payload"]
    item = {
        "type": "reasoning",
        "id": "reason-received",
        "summary": [],
        "encrypted_content": "retained-opaque-bytes",
    }
    partial = {
        "response_id": None,
        "upstream_request_id": None,
        "token_usage": None,
        "output_items": [item],
    }
    failed.update(error=RECEIVE_RESET, partial_response_payload={"path": "payloads/partial.json"})
    retry_path = base / rows[start + 2]["payload"]["request_payload"]["path"]
    retry = json.loads(retry_path.read_text())
    retry["input"].append(copy.deepcopy(item))
    native.insert(
        2 if not incremental else 3, {"type": "response_item", "payload": copy.deepcopy(item)}
    )
    return base, rows, stream, native, start, partial, retry, retry_path


@pytest.mark.parametrize("incremental", [False, True])
@pytest.mark.parametrize(
    "change",
    [
        None,
        "missing_partial",
        "partial_bytes_changed",
        "native_missing",
        "native_duplicate",
        "native_late",
        "stale_reasoning",
        "other_item_type",
        "summary_not_empty",
        "empty_encrypted_content",
        "missing_item_id",
        "response_id_present",
        "upstream_present",
        "usage_present",
        "cancelled",
        "other_error",
        "different_input",
        "different_metadata",
        "different_tools",
        "missing_retry",
        "missing_completion",
        "intervening_event",
        "duplicate_failure",
        "unknown_parent",
    ],
)
def test_only_exact_native_reasoning_continuation_closes_the_observed_trace(
    tmp_path, incremental, change
):
    from codex_dispatch_audit import audit_dispatch

    base, rows, stream, native, start, partial, retry, retry_path = reasoning_bundle(
        tmp_path, incremental
    )
    failed = rows[start + 1]["payload"]
    item = partial["output_items"][0]
    native_item = next(row for row in native if row.get("payload", {}).get("id") == item["id"])
    if change == "missing_partial":
        failed["partial_response_payload"] = None
    elif change == "partial_bytes_changed":
        item["encrypted_content"] = "different"
    elif change == "native_missing":
        native.remove(native_item)
    elif change == "native_duplicate":
        native.append(copy.deepcopy(native_item))
    elif change == "native_late":
        native.remove(native_item)
        native.append(native_item)
    elif change == "stale_reasoning":
        path = base / "payloads/failed.json"
        request = json.loads(path.read_text())
        request["input"].append(copy.deepcopy(item))
        path.write_text(json.dumps(request))
        retry["input"].append(copy.deepcopy(item))
    elif change == "other_item_type":
        item["type"] = "message"
        native_item["payload"] = copy.deepcopy(item)
        retry["input"][-1] = copy.deepcopy(item)
    elif change in {"summary_not_empty", "empty_encrypted_content", "missing_item_id"}:
        if change == "summary_not_empty":
            item["summary"] = [{"type": "summary_text", "text": "extra visible text"}]
        elif change == "empty_encrypted_content":
            item["encrypted_content"] = ""
        else:
            item["id"] = None
        native_item["payload"] = copy.deepcopy(item)
        retry["input"][-1] = copy.deepcopy(item)
    elif change == "response_id_present":
        partial["response_id"] = "partial-response"
    elif change == "upstream_present":
        partial["upstream_request_id"] = failed["upstream_request_id"] = "provider-acknowledged"
    elif change == "usage_present":
        partial["token_usage"] = {"output_tokens": 1}
    elif change == "cancelled":
        failed["type"] = "inference_cancelled"
    elif change == "other_error":
        failed["error"] = "stream disconnected before completion: another error"
    elif change == "different_input":
        retry["input"][0]["content"] = "changed instruction"
    elif change == "different_metadata":
        retry["client_metadata"]["session_id"] = "another-session"
    elif change == "different_tools":
        retry["tools"] = [{"name": "unregistered", "type": "function"}]
    elif change == "missing_retry":
        del rows[start + 2 : start + 4]
    elif change == "missing_completion":
        del rows[start + 3]
    elif change == "intervening_event":
        event = copy.deepcopy(rows[start + 1])
        event["payload"] = {"type": "protocol_event_observed"}
        rows.insert(start + 2, event)
    elif change == "duplicate_failure":
        rows.insert(start + 2, copy.deepcopy(rows[start + 1]))
    elif change == "unknown_parent":
        path = base / "payloads/failed.json"
        request = json.loads(path.read_text())
        request["previous_response_id"] = "unretained"
        path.write_text(json.dumps(request))
    (base / "payloads/partial.json").write_text(json.dumps(partial))
    retry_path.write_text(json.dumps(retry))
    for index, row in enumerate(rows, 1):
        row["seq"] = index
    write_events(base, rows)
    result = audit_dispatch(tmp_path, stream, native, model="test-model", arm="L2")
    assert bool(result["errors"]) == (change is not None)
    if change is None:
        assert result["dispatch_presend_recoveries"] == 0
        assert result["dispatch_reasoning_recoveries"] == 1
        assert result["dispatch_unreported_usage_inferences"] == 1


@pytest.mark.parametrize("change", [None, "reversed_native", "duplicate_id", "duplicate_usage"])
def test_multiple_retained_items_require_unique_ordered_native_joins(tmp_path, change):
    from codex_dispatch_audit import audit_dispatch

    base, rows, stream, native, _, partial, retry, retry_path = reasoning_bundle(tmp_path, False)
    second = {**partial["output_items"][0], "id": "second", "encrypted_content": "second-opaque"}
    partial["output_items"].append(second)
    retry["input"].append(copy.deepcopy(second))
    native.insert(3, {"type": "response_item", "payload": copy.deepcopy(second)})
    if change == "reversed_native":
        native[2], native[3] = native[3], native[2]
    elif change == "duplicate_id":
        partial["output_items"][1]["id"] = partial["output_items"][0]["id"]
        retry["input"][-1]["id"] = partial["output_items"][0]["id"]
        native[3]["payload"]["id"] = partial["output_items"][0]["id"]
    elif change == "duplicate_usage":
        native.append(
            copy.deepcopy(next(row for row in native if row["type"] == "token_usage_record"))
        )
    (base / "payloads/partial.json").write_text(json.dumps(partial))
    retry_path.write_text(json.dumps(retry))
    for index, row in enumerate(rows, 1):
        row["seq"] = index
    write_events(base, rows)
    result = audit_dispatch(tmp_path, stream, native, model="test-model", arm="L2")
    assert bool(result["errors"]) == (change is not None)
    if change is None:
        assert result["dispatch_reasoning_recoveries"] == 1
        assert result["dispatch_unreported_usage_inferences"] == 1
