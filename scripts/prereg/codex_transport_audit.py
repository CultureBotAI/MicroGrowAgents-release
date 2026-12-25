"""Prove a narrow Codex reconnect using retained requests, never an error alone."""

from __future__ import annotations

import copy
from collections import Counter
from datetime import datetime
from typing import Any, Callable

PRE_SEND_ERROR = (
    "stream disconnected before completion: failed to send websocket request: "
    "Connection closed normally"
)
REASONING_RESET_ERROR = (
    "stream disconnected before completion: WebSocket protocol error: "
    "Connection reset without closing handshake"
)


def request_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Apply the pinned client's item comparison and empty reasoning serialization."""
    result = copy.deepcopy(items)
    for item in result:
        item.pop("internal_chat_message_metadata_passthrough", None)
        if item.get("type") == "reasoning" and item.get("content") == []:
            del item["content"]
    return result


def equivalent_presend_recoveries(
    rows: list[dict[str, Any]], read: Callable[[dict[str, Any]], Any]
) -> set[str]:
    """Identify failed sends with proved equivalent retries ending in completion.

    A full retry may replace an incremental request only when every referenced
    input and response is retained locally. Preserve all inference events and
    usage joins. Partial responses, cancellations, unknown parents, intervening
    events, metadata changes and chains without a completed terminal do not qualify.
    """
    return transport_recoveries(rows, read, [])["presend"]


def _reasoning_window(
    partial: Any,
    request: dict[str, Any],
    native: list[dict[str, Any]],
    before: str | None,
    after: str,
) -> list[dict[str, Any]] | None:
    """Join complete opaque reasoning once, between the surrounding native responses."""
    if not isinstance(partial, dict) or set(partial) != {
        "response_id",
        "upstream_request_id",
        "token_usage",
        "output_items",
    }:
        return None
    if any(
        partial[key] is not None for key in ("response_id", "upstream_request_id", "token_usage")
    ):
        return None
    if not isinstance(partial["output_items"], list) or not partial["output_items"]:
        return None
    items = request_items(partial["output_items"])
    if any(
        not isinstance(item, dict)
        or set(item) != {"type", "id", "summary", "encrypted_content"}
        or item["type"] != "reasoning"
        or item["summary"] != []
        or not isinstance(item["id"], str)
        or not item["id"]
        or not isinstance(item["encrypted_content"], str)
        or not item["encrypted_content"]
        for item in items
    ):
        return None
    ids = [item["id"] for item in items]
    if len(set(ids)) != len(ids) or set(ids) & {item.get("id") for item in request["input"]}:
        return None
    observed = [
        (index, request_items([row["payload"]])[0])
        for index, row in enumerate(native)
        if row.get("type") == "response_item"
    ]
    positions = []
    for item in items:
        matches = [(index, value) for index, value in observed if value.get("id") == item["id"]]
        if len(matches) != 1 or matches[0][1] != item:
            return None
        positions.append(matches[0][0])
    if positions != sorted(positions):
        return None
    usage = [
        (index, row["payload"].get("response_id"))
        for index, row in enumerate(native)
        if row.get("type") == "token_usage_record"
    ]
    lower = [-1] if before is None else [index for index, rid in usage if rid == before]
    upper = [index for index, rid in usage if rid == after]
    if (
        len(lower) != 1
        or len(upper) != 1
        or not lower[0] < positions[0] <= positions[-1] < upper[0]
    ):
        return None
    return items


def _empty_receive_window(
    events: list[dict[str, Any]], response: Any, native: list[dict[str, Any]]
) -> bool:
    """Prove no retained context beyond the completed retry's native output.

    Null partial payloads can also represent a failed payload write. Require
    independent native timing, complete output identities and the usage join;
    do not infer that the server produced nothing or charged zero tokens.
    Native output may flush after the dispatch completion timestamp, but must
    precede its unique native usage record and exactly match retained output.
    """
    times: list[int] = []
    for row in events:
        value = row.get("wall_time_unix_ms")
        if not isinstance(value, int) or isinstance(value, bool):
            return False
        times.append(value)
    turns = [row.get("codex_turn_id") for row in events]
    if any(not isinstance(turn, str) or not turn for turn in turns) or len(set(turns)) != 1:
        return False
    if not times[0] <= times[1] < times[2] <= times[3]:
        return False
    if (
        not isinstance(response, dict)
        or response.get("response_id") != events[-1]["payload"].get("response_id")
        or not isinstance(response.get("output_items"), list)
        or not response["output_items"]
    ):
        return False
    stamps = []
    for row in native:
        value = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
        if value.utcoffset() is None:
            return False
        stamps.append(round(value.timestamp() * 1000))
    if stamps != sorted(stamps):
        return False
    usage = [
        index
        for index, row in enumerate(native)
        if row.get("type") == "token_usage_record"
        and row["payload"].get("response_id") == response["response_id"]
    ]
    if len(usage) != 1 or stamps[usage[0]] < times[3]:
        return False
    window = [
        (row, stamp)
        for row, stamp in zip(native[: usage[0]], stamps[: usage[0]])
        if stamp >= times[0]
    ]
    if any(
        row["type"] not in {"response_item", "event_msg"}
        or (
            row["type"] == "event_msg"
            and row["payload"].get("type") not in {"token_count", "item_completed"}
        )
        or (row["type"] == "response_item" and not times[2] <= stamp <= stamps[usage[0]])
        for row, stamp in window
    ):
        return False
    items = request_items(response["output_items"])
    observed = request_items(
        [row["payload"] for row, _ in window if row["type"] == "response_item"]
    )
    if items != observed:
        return False
    ids = [item.get("id") for item in items]
    if any(not isinstance(key, str) or not key for key in ids) or len(set(ids)) != len(ids):
        return False
    return all(
        sum(
            row.get("type") == "response_item" and row["payload"].get("id") == key for row in native
        )
        == 1
        for key in ids
    )


def transport_recoveries(
    rows: list[dict[str, Any]],
    read: Callable[[dict[str, Any]], Any],
    native: list[dict[str, Any]],
) -> dict[str, set[str]]:
    """Prove unchanged send/receive retries or exact retained-reasoning continuations.

    A received reasoning item is a context change, not a zero-usage send failure.
    Its complete bytes and native position must join the completed continuation.
    Adjacent links may compose only after each later link has independently
    passed. Provider usage for each failed inference remains unreported.
    """
    starts: Counter[str] = Counter()
    ends: Counter[str] = Counter()
    requests: dict[str, dict[str, Any] | None] = {}
    histories: dict[str, list[dict[str, Any]]] = {}
    completed: set[str] = set()
    candidates: dict[str, tuple[str, str, Any]] = {}
    previous_responses: dict[str, str | None] = {}
    response_ids: dict[str, str] = {}
    start_rows: dict[str, dict[str, Any]] = {}
    end_rows: dict[str, dict[str, Any]] = {}
    outputs: dict[str, Any] = {}
    last_response: str | None = None
    for index, row in enumerate(rows):
        event = row["payload"]
        kind = event["type"]
        if not kind.startswith("inference_"):
            continue
        key = event["inference_call_id"]
        if kind == "inference_started":
            starts[key] += 1
            start_rows[key] = row
            previous_responses[key] = last_response
            request = copy.deepcopy(read(event["request_payload"]))
            parent = request.pop("previous_response_id", None)
            if not isinstance(request.get("input"), list) or (
                parent is not None and parent not in histories
            ):
                requests[key] = None
                continue
            request["input"] = histories.get(parent, []) + request_items(request["input"])
            request.get("client_metadata", {}).pop("x-codex-ws-stream-request-start-ms", None)
            requests[key] = request
        elif kind == "inference_completed":
            ends[key] += 1
            completed.add(key)
            response_ids[key] = last_response = event["response_id"]
            response = read(event["response_payload"])
            end_rows[key], outputs[key] = row, response
            request = requests.get(key)
            if (
                request is not None
                and response.get("response_id") == event.get("response_id")
                and isinstance(response.get("output_items"), list)
            ):
                histories[event["response_id"]] = request["input"] + request_items(
                    response["output_items"]
                )
        elif kind in {"inference_failed", "inference_cancelled"}:
            ends[key] += 1
            end_rows[key] = row
            next_event = rows[index + 1]["payload"] if index + 1 < len(rows) else {}
            if (
                kind == "inference_failed"
                and "upstream_request_id" in event
                and event["upstream_request_id"] is None
                and "partial_response_payload" in event
                and next_event.get("type") == "inference_started"
            ):
                partial_ref = event["partial_response_payload"]
                if event.get("error") == PRE_SEND_ERROR and partial_ref is None:
                    candidates[key] = (next_event["inference_call_id"], "presend", None)
                elif (
                    event.get("error") == REASONING_RESET_ERROR
                    and partial_ref is None
                    and index > 0
                    and rows[index - 1] == start_rows.get(key)
                ):
                    candidates[key] = (next_event["inference_call_id"], "empty_receive", None)
                elif event.get("error") == REASONING_RESET_ERROR and partial_ref is not None:
                    candidates[key] = (
                        next_event["inference_call_id"],
                        "reasoning",
                        read(partial_ref),
                    )
    result: dict[str, set[str]] = {"presend": set(), "reasoning": set(), "empty_receive": set()}
    terminals: dict[str, str] = {}
    for failed, (retry, mode, partial) in reversed(candidates.items()):
        request, continued = requests.get(failed), requests.get(retry)
        terminal = retry if retry in completed else terminals.get(retry)
        if not (
            starts[failed] == ends[failed] == starts[retry] == ends[retry] == 1
            and failed not in completed
            and terminal is not None
            and request is not None
            and continued is not None
        ):
            continue
        if terminal != retry:
            # Compose only adjacent proved links within one timed native turn.
            chain_rows = [start_rows[failed], end_rows[failed], start_rows[retry], end_rows[terminal]]
            clock_values = [row.get("wall_time_unix_ms") for row in chain_rows]
            times = [value for value in clock_values
                     if isinstance(value, int) and not isinstance(value, bool)]
            turns = [row.get("codex_turn_id") for row in chain_rows]
            if (
                len(times) != len(chain_rows)
                or not times[0] <= times[1] < times[2] <= times[3]
                or any(not isinstance(turn, str) or not turn for turn in turns)
                or len(set(turns)) != 1
            ):
                continue
        if mode == "presend":
            if request == continued:
                result[mode].add(failed)
                terminals[failed] = terminal
            continue
        if mode == "empty_receive":
            if request == continued and _empty_receive_window(
                [start_rows[failed], end_rows[failed], start_rows[retry], end_rows[terminal]],
                outputs[terminal],
                native,
            ):
                result[mode].add(failed)
                terminals[failed] = terminal
            continue
        items = _reasoning_window(
            partial, request, native, previous_responses[failed], response_ids[terminal]
        )
        if (
            items is not None
            and continued["input"] == request["input"] + items
            and {k: v for k, v in request.items() if k != "input"}
            == {k: v for k, v in continued.items() if k != "input"}
        ):
            result[mode].add(failed)
            terminals[failed] = terminal
    return result


def recovered_cli_diagnostics(
    rows: list[dict[str, Any]], stream: list[dict[str, Any]], recovered: set[str]
) -> list[str]:
    """Join exact CLI retry notices to already proved consecutive receive failures."""
    notices = [(i, row) for i, row in enumerate(stream) if row.get("type") == "error"]
    if not notices:
        return []
    starts = [i for i, row in enumerate(stream) if row.get("type") == "turn.started"]
    ends = [i for i, row in enumerate(stream) if row.get("type") == "turn.completed"]
    answers = [i for i, row in enumerate(stream) if row.get("type") == "item.completed"
               and row.get("item", {}).get("type") == "agent_message"]
    if (
        len(starts) != 1 or len(ends) != 1 or ends[0] != len(stream) - 1
        or len(answers) != 1 or not starts[0] < answers[0] < ends[0]
        or any(row.get("type") == "turn.failed" for row in stream)
        or any(not starts[0] < i < answers[0] or set(row) != {"type", "message"}
               for i, row in notices)
    ):
        return []
    expected: Counter[str] = Counter()
    attempt = 0
    for row in rows:
        event = row["payload"]
        if (
            event["type"] == "inference_failed"
            and event["inference_call_id"] in recovered
            and event.get("error") == REASONING_RESET_ERROR
        ):
            attempt += 1
            if attempt <= 5:
                expected[f"Reconnecting... {attempt}/5 ({REASONING_RESET_ERROR})"] += 1
        elif event["type"] != "inference_started":
            attempt = 0
    observed: list[str] = []
    for _, row in notices:
        message = row.get("message")
        if not isinstance(message, str):
            return []
        observed.append(message)
    if Counter(observed) - expected:
        return []
    return observed
