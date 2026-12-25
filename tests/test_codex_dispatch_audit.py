"""Nested dispatches must join CLI evidence, including rejected operations (#855)."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from tests.test_codex_program_runtime import trace  # noqa: E402


def bundle(tmp_path):
    """Minimal retained shapes from a real CLI 0.154.0 synthetic trace bundle."""
    base = tmp_path / "trace" / "trace-example"
    base.mkdir(parents=True)
    (base / "payloads").mkdir()
    (base / "manifest.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "root_thread_id": "thread-1",
                "rollout_id": "thread-1",
                "raw_event_log": "trace.jsonl",
            }
        )
    )
    rows = []

    def payload(value):
        path = f"payloads/{len(list((base / 'payloads').iterdir())) + 1}.json"
        (base / path).write_text(json.dumps(value))
        return {"path": path}

    def event(kind, **values):
        rows.append(
            {
                "seq": len(rows) + 1,
                "schema_version": 1,
                "rollout_id": "thread-1",
                "thread_id": "thread-1",
                "payload": {"type": kind, **values},
            }
        )

    event(
        "inference_started",
        inference_call_id="inf-1",
        model="test-model",
        provider_name="OpenAI",
        request_payload=payload({"model": "test-model"}),
    )
    event(
        "inference_completed",
        inference_call_id="inf-1",
        response_id="response-1",
        response_payload=payload({}),
    )
    event(
        "code_cell_started",
        runtime_cell_id="1",
        model_visible_call_id="call-1",
        source_js="text(await tools.mcp__evidence__echo({text:'probe-731'}));",
    )
    event(
        "tool_call_started",
        tool_call_id="tool-1",
        requester={"type": "code_cell", "runtime_cell_id": "1"},
        invocation_payload=payload(
            {
                "tool_name": "echo",
                "tool_namespace": "mcp__evidence",
                "payload": {"type": "function", "arguments": '{"text":"probe-731"}'},
            }
        ),
    )
    event(
        "tool_call_ended",
        tool_call_id="tool-1",
        status="completed",
        result_payload=payload(
            {
                "type": "code_mode_response",
                "value": {
                    "content": [{"type": "text", "text": '{"echo":"probe-731"}'}],
                    "isError": False,
                },
            }
        ),
    )
    event("code_cell_ended", runtime_cell_id="1", status="completed")
    event("codex_turn_ended", status="completed")
    event("thread_ended", thread_id="thread-1", status="completed")
    event("rollout_ended", status="completed")
    write_events(base, rows)
    return base, rows


def write_events(base, rows):
    (base / "trace.jsonl").write_text("\n".join(json.dumps(row) for row in rows) + "\n")


def audit(tmp_path):
    from codex_dispatch_audit import audit_dispatch

    stream, native, _ = trace()
    return audit_dispatch(tmp_path, stream, native, model="test-model", arm="L2")


def test_complete_runtime_dispatch_joins_native_and_cli(tmp_path):
    bundle(tmp_path)
    assert audit(tmp_path)["errors"] == []


@pytest.mark.parametrize(
    "change",
    [
        "patch",
        "missing_end",
        "extra_end",
        "request",
        "result",
        "cell",
        "source",
        "sequence",
        "missing_file",
        "escape",
        "model",
        "missing_rollout_end",
    ],
)
def test_hidden_or_unjoined_operations_cannot_pass_dispatch_audit(tmp_path, change):
    base, rows = bundle(tmp_path)
    invocation = base / rows[3]["payload"]["invocation_payload"]["path"]
    if change == "patch":
        value = json.loads(invocation.read_text())
        value.update(
            tool_name="apply_patch",
            tool_namespace=None,
            payload={"type": "custom", "input": "*** Begin Patch\n*** End Patch"},
        )
        invocation.write_text(json.dumps(value))
        rows[4]["payload"]["status"] = "failed"
    elif change == "missing_end":
        rows[4]["payload"]["type"] = "unrelated_event"
    elif change == "extra_end":
        rows.append(copy.deepcopy(rows[4]))
        rows[-1]["seq"] = len(rows)
    elif change == "request":
        value = json.loads(invocation.read_text())
        value["payload"]["arguments"] = '{"text":"different"}'
        invocation.write_text(json.dumps(value))
    elif change == "result":
        (base / rows[4]["payload"]["result_payload"]["path"]).write_text(
            '{"type":"error","error":"rejected"}'
        )
    elif change == "cell":
        rows[3]["payload"]["requester"]["runtime_cell_id"] = "unknown"
    elif change == "source":
        rows[2]["payload"]["source_js"] = "text('unrelated native call');"
    elif change == "sequence":
        rows[3]["seq"] = 99
    elif change == "missing_file":
        invocation.unlink()
    elif change == "escape":
        rows[3]["payload"]["invocation_payload"]["path"] = "../../outside.json"
    elif change == "model":
        rows[0]["payload"]["model"] = "substitute-model"
    elif change == "missing_rollout_end":
        rows.pop()
    write_events(base, rows)
    assert audit(tmp_path)["errors"]


def test_malformed_cli_completion_becomes_a_trace_failure_instead_of_crashing(tmp_path):
    from codex_dispatch_audit import audit_dispatch

    bundle(tmp_path)
    stream, native, _ = trace()
    stream[2]["item"]["result"]["content"] = []
    assert audit_dispatch(tmp_path, stream, native, model="test-model", arm="L2")["errors"]
