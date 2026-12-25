"""Reported computation errors are distinct from incomplete dispatch traces (#869)."""

from __future__ import annotations

import copy
import json

import pytest

from tests.test_codex_dispatch_audit import bundle, write_events
from tests.test_codex_program_runtime import trace


@pytest.mark.parametrize(
    "change",
    [
        None,
        "timing_header",
        "changed_header",
        "missing_initial",
        "duplicate_initial",
        "yielded_initial",
        "changed_initial",
        "missing_error",
        "empty_error",
        "non_result",
        "cell_id",
        "missing_receipt",
        "duplicate_receipt",
        "changed_error",
        "changed_partial_output",
        "late_receipt",
        "missing_end",
        "duplicate_end",
        "terminated",
        "unregistered_tool",
        "missing_tool_end",
    ],
)
def test_terminal_script_error_requires_its_complete_reported_lifecycle(tmp_path, change):
    """Use the pinned client's real Result/error-text/native-output wire shapes."""
    from codex_dispatch_audit import audit_dispatch

    base, rows = bundle(tmp_path)
    stream, native, _ = trace()
    source = native[2]["payload"]["input"] + "\nthrow new TypeError('unmatched row');"
    native[2]["payload"]["input"] = rows[2]["payload"]["source_js"] = source
    error = "TypeError: unmatched row\n    at exec_main.mjs:2:7"
    partial = [{"type": "input_text", "text": "retained partial output"}]
    result = {
        "response": {
            "Result": {
                "cell_id": "1",
                "content_items": partial,
                "error_text": error,
                "code_mode_host_duration": {"secs": 0, "nanos": 1000},
            }
        }
    }
    original_result = copy.deepcopy(result)
    native[3]["payload"]["output"] = partial + [
        {"type": "input_text", "text": "Script error:\n" + error}
    ]
    end = rows[5]["payload"]
    end.update(status="failed", response_payload={"path": "payloads/failed-end.json"})
    initial = copy.deepcopy(rows[5])
    initial["payload"].update(
        type="code_cell_initial_response",
        response_payload={"path": "payloads/failed-initial.json"},
    )
    rows.insert(5, initial)

    if change in {"timing_header", "changed_header"}:
        native[3]["payload"]["output"].insert(
            0,
            {
                "type": "input_text",
                "text": (
                    "Script failed\nWall time 0.1 seconds\nOutput:\n"
                    if change == "timing_header"
                    else "Script completed\nWall time 0.1 seconds\nOutput:\n"
                ),
            },
        )
    elif change == "missing_initial":
        rows.remove(initial)
    elif change == "duplicate_initial":
        rows.insert(5, copy.deepcopy(initial))
    elif change == "yielded_initial":
        initial["payload"]["status"] = "yielded"
    elif change == "changed_initial":
        original_result["response"]["Result"]["error_text"] = "different"
    elif change == "missing_error":
        del result["response"]["Result"]["error_text"]
    elif change == "empty_error":
        result["response"]["Result"]["error_text"] = ""
    elif change == "non_result":
        result["response"] = {"Terminated": {"cell_id": "1"}}
    elif change == "cell_id":
        result["response"]["Result"]["cell_id"] = "different-cell"
    elif change == "missing_receipt":
        native.pop(3)
    elif change == "duplicate_receipt":
        native.insert(3, copy.deepcopy(native[3]))
    elif change == "changed_error":
        native[3]["payload"]["output"][-1]["text"] = "different error"
    elif change == "changed_partial_output":
        native[3]["payload"]["output"][0] = {"type": "input_text", "text": "different"}
    elif change == "late_receipt":
        native.append(native.pop(3))
    elif change == "missing_end":
        rows.pop(6)
    elif change == "duplicate_end":
        rows.insert(6, copy.deepcopy(rows[6]))
    elif change == "terminated":
        end["status"] = "terminated"
    elif change == "unregistered_tool":
        invocation_path = base / rows[3]["payload"]["invocation_payload"]["path"]
        invocation = json.loads(invocation_path.read_text())
        invocation.update(tool_name="apply_patch", tool_namespace=None)
        invocation_path.write_text(json.dumps(invocation))
    elif change == "missing_tool_end":
        rows[4]["payload"]["type"] = "unrelated_event"

    (base / "payloads/failed-initial.json").write_text(json.dumps(original_result))
    (base / "payloads/failed-end.json").write_text(json.dumps(result))
    for index, row in enumerate(rows, 1):
        row["seq"] = index
    write_events(base, rows)
    audit = audit_dispatch(tmp_path, stream, native, model="test-model", arm="L2")
    if change in {None, "timing_header"}:
        assert audit["errors"] == []
        assert audit["dispatch_failed_cells"] == 1
    else:
        assert audit["errors"]
