"""Certify the retained Codex 0.154.0 dispatch bundle, including nested failures.

CLI MCP items omit some rejected built-in operations. The optional native trace
bundle records the shared runtime boundary, cell ownership and complete inputs.
Never infer its contents by interpreting model-authored JavaScript.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from codex_runtime import read_jsonl, value_hash
from codex_transport_audit import recovered_cli_diagnostics, transport_recoveries


def audit_dispatch(
    work: Path,
    stream: list[dict[str, Any]],
    native: list[dict[str, Any]],
    *,
    model: str,
    arm: str,
    enforce_surface: bool = False,
) -> dict[str, Any]:
    """Require complete dispatch/cell lifecycles and native/CLI identity joins."""
    try:
        return _audit(work, stream, native, model, arm, enforce_surface)
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
        return {"errors": ["dispatch bundle: " + str(exc)]}


def declared_tools(request: dict[str, Any]) -> Counter[tuple[str, str]]:
    """Read native Responses tool declarations, including AdditionalTools input items."""
    result: Counter[tuple[str, str]] = Counter()

    def collect(rows, prefix=""):
        if not isinstance(rows, list):
            raise ValueError("outgoing tool declarations are not a list")
        for row in rows:
            name = prefix + row["name"]
            if row["type"] == "namespace":
                collect(row["tools"], name + ".")
            else:
                result[(name, row["type"])] += 1

    collect(request.get("tools", []))
    for item in request.get("input", []):
        if item.get("type") == "additional_tools":
            collect(item["tools"])
    return result


def _audit(work, stream, native, model, arm, enforce_surface):
    manifests = list((work / "trace").glob("*/manifest.json"))
    if len(manifests) != 1:
        raise ValueError("exactly one independent trace bundle is required")
    base = manifests[0].parent
    manifest = json.loads(manifests[0].read_text())
    threads = [row["thread_id"] for row in stream if row.get("type") == "thread.started"]
    if (
        len(threads) != 1
        or any(manifest.get(key) != threads[0] for key in ("root_thread_id", "rollout_id"))
        or manifest.get("schema_version") != 1
        or manifest.get("raw_event_log") != "trace.jsonl"
    ):
        raise ValueError("trace manifest differs from the native session")
    thread = threads[0]
    rows = read_jsonl(base / "trace.jsonl")
    if not rows or any(
        row.get("schema_version") != 1
        or row.get("seq") != index
        or row.get("rollout_id") != thread
        or row.get("thread_id") not in (None, thread)
        for index, row in enumerate(rows, 1)
    ):
        raise ValueError("dispatch sequence or session identity is incomplete")

    def read(ref):
        path = base / ref["path"]
        if not path.resolve().is_relative_to((base / "payloads").resolve()):
            raise ValueError("dispatch payload escapes its bundle")
        return json.loads(path.read_text())

    from codex_cell_audit import reported_cell_errors

    recoveries = transport_recoveries(rows, read, native)
    recovered_sends = recoveries["presend"]
    recovered_reasoning = recoveries["reasoning"]
    recovered_empty_receive = recoveries["empty_receive"]
    recovered = recovered_sends | recovered_reasoning | recovered_empty_receive
    failed_cells = reported_cell_errors(rows, native, read)
    errors = []
    calls, ends, cells, cell_ends, cell_sources = {}, {}, {}, {}, {}
    inferences, responses = {}, {}
    surfaces, response_surfaces = {}, {}
    terminal = Counter()
    for row in rows:
        event = row["payload"]
        kind = event["type"]
        # Check all referenced files, including runtime events unused by the join.
        for key, ref in event.items():
            if key.endswith("_payload") and ref is not None:
                read(ref)
        if kind == "inference_started":
            key = event["inference_call_id"]
            if key in inferences or event["model"] != model or event["provider_name"] != "OpenAI":
                errors.append("dispatch inference identity/model differs")
            request = read(event["request_payload"])
            if request.get("model") != model:
                errors.append("dispatch inference request uses a different model")
            if enforce_surface:
                expected = (
                    Counter({("functions.exec", "custom"): 1, ("functions.wait", "function"): 1})
                    if arm in {"L2", "L3"}
                    else Counter()
                )
                current = declared_tools(request)
                previous = request.get("previous_response_id")
                if previous is not None:
                    redeclared = "tools" in request or any(
                        item.get("type") == "additional_tools" for item in request.get("input", [])
                    )
                    if previous not in response_surfaces or redeclared:
                        errors.append("incremental tool declarations lack a valid local parent")
                    current = response_surfaces.get(previous, Counter())
                if current != expected:
                    errors.append("outgoing tool declarations differ from the registered arm")
                surfaces[key] = current
            inferences[key] = event
        elif kind == "inference_completed":
            key = event["inference_call_id"]
            if key not in inferences or key in responses:
                errors.append("dispatch inference completion lacks a unique request")
            responses[key] = event.get("response_id")
            if enforce_surface:
                response_surfaces[event["response_id"]] = surfaces.get(key, Counter())
        elif kind in {"inference_failed", "inference_cancelled"}:
            if event["inference_call_id"] not in recovered:
                errors.append("dispatch inference did not complete")
        elif kind == "code_cell_started":
            key = event["runtime_cell_id"]
            if key in cells:
                errors.append("duplicate code cell")
            cells[key] = event["model_visible_call_id"]
            cell_sources[key] = event["source_js"]
        elif kind == "code_cell_ended":
            key = event["runtime_cell_id"]
            terminal_result = event["status"] == "completed" or (
                event["status"] == "failed" and key in failed_cells
            )
            if key not in cells or key in cell_ends or not terminal_result:
                errors.append("code cell lacks a unique completed lifecycle")
            cell_ends[key] = event
        elif kind == "tool_call_started":
            key = event["tool_call_id"]
            if key in calls:
                errors.append("duplicate runtime tool call")
            calls[key] = event
        elif kind == "tool_call_ended":
            key = event["tool_call_id"]
            if key not in calls or key in ends:
                errors.append("runtime tool completion lacks a unique request")
            ends[key] = event
        elif kind in {"codex_turn_ended", "thread_ended", "rollout_ended"}:
            terminal[kind] += 1
            if event.get("status") != "completed":
                errors.append("dispatch session has a non-completed terminal state")
    if terminal != Counter({"codex_turn_ended": 1, "thread_ended": 1, "rollout_ended": 1}):
        errors.append("dispatch session lacks its unique terminal states")
    if set(inferences) != set(responses) | recovered:
        errors.append("dispatch inference coverage is incomplete")
    response_ids = [
        r["payload"]["response_id"] for r in native if r.get("type") == "token_usage_record"
    ]
    if Counter(responses.values()) != Counter(response_ids):
        errors.append("dispatch/native inference response identities differ")
    direct = {
        r["payload"]["call_id"]: r["payload"]
        for r in native
        if r.get("type") == "response_item"
        and r["payload"].get("type") in {"custom_tool_call", "function_call"}
    }
    execs = {key for key, value in direct.items() if value["name"] == "exec"}
    for key, cid in cells.items():
        source = direct.get(cid, {}).get("input", "")
        first, _, rest = source.partition("\n")
        if first.lstrip().startswith("// @exec:"):
            source = rest
        if cell_sources[key] != source:
            errors.append("runtime cell source differs from the native exec request")
    if set(cells) != set(cell_ends) or Counter(cells.values()) != Counter(execs):
        errors.append("dispatch cells do not cover native exec calls exactly")
    observed, waits = Counter(), Counter()
    for key, event in calls.items():
        if key not in ends:
            continue
        invocation = read(event["invocation_payload"])
        name, namespace = invocation["tool_name"], invocation.get("tool_namespace")
        requester = event["requester"]
        if requester["type"] == "model":
            cid = event.get("model_visible_call_id")
            if namespace is not None or name != "wait" or direct.get(cid, {}).get("name") != "wait":
                errors.append("unregistered direct runtime tool")
            waits[cid] += 1
            continue
        if requester["type"] != "code_cell" or requester.get("runtime_cell_id") not in cells:
            errors.append("runtime tool lacks its owning native code cell")
        if arm not in {"L2", "L3"} or not (
            namespace == "mcp__evidence"
            or (namespace is None and name in {"list_mcp_resources", "list_mcp_resource_templates"})
        ):
            errors.append("unregistered nested runtime tool: " + name)
            continue
        payload = invocation["payload"]
        if payload["type"] != "function":
            errors.append("runtime MCP invocation is not a function")
            continue
        arguments = json.loads(payload["arguments"])
        result = read(ends[key]["result_payload"])
        if result["type"] != "code_mode_response":
            errors.append("runtime MCP call lacks a bounded completion")
            continue
        value = result["value"]
        if namespace == "mcp__evidence":
            content = value["content"]
            if len(content) != 1 or content[0]["type"] != "text":
                raise ValueError("unexpected runtime MCP result shape")
            value = json.loads(content[0]["text"])
            server = "evidence"
        else:
            value = json.loads(value)
            server = "codex"
        observed[(server, name, value_hash(arguments), value_hash(value))] += 1
    if set(calls) != set(ends):
        errors.append("runtime tool request/completion coverage differs")
    if waits != Counter(key for key, value in direct.items() if value["name"] == "wait"):
        errors.append("dispatch/native wait coverage differs")
    expected = Counter()
    for row in stream:
        item = row.get("item", {})
        if row.get("type") == "item.completed" and item.get("type") == "mcp_tool_call":
            value = json.loads(item["result"]["content"][0]["text"])
            expected[
                (item["server"], item["tool"], value_hash(item.get("arguments")), value_hash(value))
            ] += 1
    if observed != expected:
        errors.append("runtime dispatch/CLI MCP coverage differs")
    diagnostics = recovered_cli_diagnostics(rows, stream, recovered)
    return {
        "errors": errors,
        "dispatch_calls": len(calls),
        "dispatch_cells": len(cells),
        "dispatch_inferences": len(inferences),
        "dispatch_presend_recoveries": len(recovered_sends),
        "dispatch_reasoning_recoveries": len(recovered_reasoning),
        "dispatch_empty_receive_recoveries": len(recovered_empty_receive),
        # A missing completion/usage join does not establish a zero token charge.
        "dispatch_unreported_usage_inferences": len(set(inferences) - set(responses)),
        "dispatch_failed_cells": len(failed_cells),
        **({"dispatch_reconnect_diagnostics": diagnostics} if diagnostics else {}),
    }
