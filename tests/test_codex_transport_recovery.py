"""A proved pre-send reconnect is distinct from an incomplete response (#864)."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from codex_dispatch_audit import audit_dispatch  # noqa: E402
from tests.test_codex_dispatch_audit import bundle, write_events  # noqa: E402
from tests.test_codex_program_runtime import trace  # noqa: E402

PRE_SEND_ERROR = (
    "stream disconnected before completion: failed to send websocket request: "
    "Connection closed normally"
)


def reconnect_bundle(tmp_path, *, incremental=False):
    """Use native request, response and pre-send failure shapes without study content."""
    base, rows = bundle(tmp_path)
    stream, native, _ = trace()
    first, completion = copy.deepcopy(rows[:2])
    failed = copy.deepcopy(first)
    failed["payload"].update(
        inference_call_id="failed-send", request_payload={"path": "payloads/failed.json"}
    )
    failure = copy.deepcopy(first)
    failure["payload"] = {
        "type": "inference_failed",
        "inference_call_id": "failed-send",
        "upstream_request_id": None,
        "error": PRE_SEND_ERROR,
        "partial_response_payload": None,
    }
    request = {
        "model": "test-model",
        "input": [{"type": "message", "role": "user", "content": "invented probe"}],
        "client_metadata": {"session_id": "thread-1", "x-codex-ws-stream-request-start-ms": "1"},
    }
    retry = copy.deepcopy(request)
    retry["client_metadata"]["x-codex-ws-stream-request-start-ms"] = "2"
    prefix = []
    if incremental:
        first["payload"].update(
            inference_call_id="inf-0", request_payload={"path": "payloads/first.json"}
        )
        completion["payload"].update(
            inference_call_id="inf-0",
            response_id="response-0",
            response_payload={"path": "payloads/first-response.json"},
        )
        (base / "payloads/first.json").write_text(json.dumps(request))
        output = [
            {"type": "reasoning", "id": "reason-0", "encrypted_content": "sealed", "content": []}
        ]
        (base / "payloads/first-response.json").write_text(
            json.dumps({"response_id": "response-0", "output_items": output})
        )
        delta = [{"type": "message", "role": "user", "content": "same continuation"}]
        request.update(previous_response_id="response-0", input=delta)
        retry["input"] += output + delta
        del retry["input"][1]["content"]
        prefix = [first, completion]
        usage = copy.deepcopy(next(r for r in native if r["type"] == "token_usage_record"))
        usage["payload"]["response_id"] = "response-0"
        native.insert(0, usage)
    (base / "payloads/failed.json").write_text(json.dumps(request))
    (base / rows[0]["payload"]["request_payload"]["path"]).write_text(json.dumps(retry))
    rows = prefix + [failed, failure] + rows
    return base, rows, stream, native


@pytest.mark.parametrize("incremental", [False, True])
@pytest.mark.parametrize(
    "change",
    [
        None,
        "partial",
        "upstream",
        "receive_failure",
        "cancelled",
        "missing_retry",
        "different_input",
        "different_model",
        "different_metadata",
        "duplicate_terminal",
        "intervening_event",
        "missing_request",
        "missing_completion",
        "reasoning_changed",
        "unknown_parent",
    ],
)
def test_only_equivalent_presend_recovery_can_complete_inference_coverage(
    tmp_path, incremental, change
):
    base, rows, stream, native = reconnect_bundle(tmp_path, incremental=incremental)
    start = 2 if incremental else 0
    failure = rows[start + 1]["payload"]
    retry_path = base / rows[start + 2]["payload"]["request_payload"]["path"]
    if change == "partial":
        (base / "payloads/partial.json").write_text('{"output_items":[{"type":"message"}]}')
        failure["partial_response_payload"] = {"path": "payloads/partial.json"}
    elif change == "upstream":
        failure["upstream_request_id"] = "already-accepted"
    elif change == "receive_failure":
        failure["error"] = "stream disconnected before completion: incomplete response"
    elif change == "cancelled":
        failure["type"] = "inference_cancelled"
    elif change == "missing_retry":
        del rows[start + 2 : start + 4]
    elif change in {
        "different_input",
        "different_model",
        "different_metadata",
        "reasoning_changed",
    }:
        value = json.loads(retry_path.read_text())
        if change == "different_input":
            value["input"][-1]["content"] = "changed continuation"
        elif change == "different_model":
            value["model"] = "other-model"
        elif change == "different_metadata":
            value["client_metadata"]["session_id"] = "other-session"
        elif incremental:
            value["input"][1]["encrypted_content"] = "changed"
        else:
            value["reasoning"] = {"effort": "different"}
        retry_path.write_text(json.dumps(value))
    elif change == "duplicate_terminal":
        rows.insert(start + 2, copy.deepcopy(rows[start + 1]))
    elif change == "intervening_event":
        extra = copy.deepcopy(rows[start + 1])
        extra["payload"] = {"type": "protocol_event_observed"}
        rows.insert(start + 2, extra)
    elif change == "missing_request":
        del rows[start]
    elif change == "missing_completion":
        del rows[start + 3]
    elif change == "unknown_parent":
        value = json.loads((base / "payloads/failed.json").read_text())
        value["previous_response_id"] = "not-retained"
        (base / "payloads/failed.json").write_text(json.dumps(value))
    for index, row in enumerate(rows, 1):
        row["seq"] = index
    write_events(base, rows)
    result = audit_dispatch(tmp_path, stream, native, model="test-model", arm="L2")
    assert bool(result["errors"]) == (change is not None)
    if change is None:
        assert result["dispatch_presend_recoveries"] == 1
        # #876: no completed usage join is different from a known zero charge.
        assert result["dispatch_unreported_usage_inferences"] == 1
