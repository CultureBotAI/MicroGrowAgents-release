"""Certify directly returned script errors without calling them successful computations."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
import re
from typing import Any


def reported_cell_errors(
    rows: list[dict[str, Any]],
    native: list[dict[str, Any]],
    read: Callable[[dict[str, Any]], Any],
) -> set[str]:
    """Prove a unique failed Result and its exact model-visible text/error receipt.

    This narrow rule covers an error returned by the initial exec call. Yielded,
    terminated, missing and duplicate lifecycles cannot use this certification.
    All model, source, dispatch, tool and budget audits still apply separately.
    """
    events: dict[str, dict[str, list[tuple[int, dict[str, Any]]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for row in rows:
        event = row["payload"]
        if event["type"] in {"code_cell_started", "code_cell_initial_response", "code_cell_ended"}:
            events[event["runtime_cell_id"]][event["type"]].append((row["seq"], event))
    items = [row["payload"] for row in native if row.get("type") == "response_item"]
    finals = [
        index
        for index, item in enumerate(items)
        if item.get("type") == "message" and item.get("phase") == "final_answer"
    ]
    proved = set()
    for cell, kinds in events.items():
        groups = [
            kinds[kind]
            for kind in ("code_cell_started", "code_cell_initial_response", "code_cell_ended")
        ]
        if any(len(group) != 1 for group in groups):
            continue
        (start_seq, start), (initial_seq, initial), (end_seq, end) = [g[0] for g in groups]
        if not start_seq < initial_seq < end_seq or any(
            event.get("status") != "failed" or not event.get("response_payload")
            for event in (initial, end)
        ):
            continue
        response = read(end["response_payload"])
        if response != read(initial["response_payload"]):
            continue
        envelope = response.get("response", {}) if isinstance(response, dict) else {}
        if not isinstance(envelope, dict) or set(envelope) != {"Result"}:
            continue
        result = envelope["Result"]
        if not isinstance(result, dict):
            continue
        error, partial = result.get("error_text"), result.get("content_items")
        if (
            result.get("cell_id") != cell
            or not isinstance(error, str)
            or not error.strip()
            or not isinstance(partial, list)
            or any(
                not isinstance(item, dict)
                or set(item) != {"type", "text"}
                or item["type"] != "input_text"
                or not isinstance(item["text"], str)
                for item in partial
            )
        ):
            continue
        cid = start["model_visible_call_id"]
        calls = [
            i
            for i, item in enumerate(items)
            if item.get("type") == "custom_tool_call"
            and item.get("call_id") == cid
            and item.get("name") == "exec"
        ]
        receipts = [
            (i, item.get("output"))
            for i, item in enumerate(items)
            if item.get("type") == "custom_tool_call_output" and item.get("call_id") == cid
        ]
        if len(calls) != 1 or len(receipts) != 1 or len(finals) != 1:
            continue
        index, output = receipts[0]
        if not calls[0] < index < finals[0] or not isinstance(output, list):
            continue
        expected = partial + [{"type": "input_text", "text": "Script error:\n" + error}]
        if len(output) == len(expected) + 1:
            header = output[0]
            if not (
                isinstance(header, dict)
                and set(header) == {"type", "text"}
                and header["type"] == "input_text"
                and isinstance(header["text"], str)
                and re.fullmatch(
                    r"Script failed\nWall time \d+(?:\.\d+)? seconds\nOutput:\n", header["text"]
                )
            ):
                continue
            output = output[1:]
        if output == expected:
            proved.add(cell)
    return proved
