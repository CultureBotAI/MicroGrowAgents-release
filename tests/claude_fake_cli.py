"""Invented Claude Code CLI sessions for the Claude cohort tests; nothing here calls a model.

Two uses share one session builder:

* ``valid_session`` returns a synthetic, internally consistent stream-json event list and
  native transcript; ``MUTATIONS`` turns it into each registered audit rejection case.
* Run as a script (through ``write_fake_cli``), it stands in for the pinned ``claude``
  binary: it parses the registered flags, talks JSON-RPC to the real evidence server named
  in ``--mcp-config``, prints stream-json and writes the native transcript under
  ``$CLAUDE_CONFIG_DIR/projects/<cwd slug>/<session-id>.jsonl``. Behaviour comes from a
  scenario file, because the launcher passes no unregistered environment variable.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

CLI_VERSION = "2.1.292"
TOOL_ROLES = {"L2", "L3", "L3_child"}
PROPOSAL: dict[str, Any] = {
    "factors": [
        {
            "name": "Methanol",
            "min": 1,
            "max": 2,
            "unit": "mM",
            "objective_rationale": "invented fixture rationale",
        }
    ],
    "excluded": [],
    "objectives_addressed": ["biomass", "nd_depletion"],
    "notes": "invented fixture",
    "evidence_assessments": [],
}
CHILD_REPORT: dict[str, Any] = {"report": "invented", "sources": [], "uncertainties": []}
SESSION_CONTEXT_VALUE = "invented-account-identity"
#: The identity line the pinned binary sends ahead of the system prompt (live probe).
CLI_PREFIX = "You are a Claude agent, built on Anthropic's Claude Agent SDK."
STRUCTURED_OUTPUT_DESCRIPTION = (
    "Use this tool to return your final response in the requested structured format. You "
    "MUST call this tool exactly once at the end of your response to provide the structured "
    "output.")


def _stamp(offset: float = 0.0) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + offset)) + ".000Z"


def _usage() -> dict[str, int]:
    return {
        "input_tokens": 10,
        "output_tokens": 5,
        "cache_read_input_tokens": 0,
        "cache_creation_input_tokens": 0,
    }


def valid_session(
    *,
    session_id: str,
    model: str,
    role: str,
    tools: list[str],
    system: str,
    prompt: str,
    answer: Any,
    calls: list[tuple[Any, ...]] | None = None,
    effort: str = "high",
    schema: Any = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (stream events, native records) for one successful registered session.

    The attachments are the ones a live 2.1.292 session writes (synthetic probe,
    2026-10-10): environment, model identity, token reminder, session context, date, the
    organization bookkeeping record and two prompt snapshots, the second with the CLI's
    identity prefix and the tools as sent (StructuredOutput carrying ``schema``).
    """
    calls = calls or []
    base = {"sessionId": session_id, "version": CLI_VERSION}
    stream: list[dict[str, Any]] = [
        {
            "type": "system",
            "subtype": "init",
            "session_id": session_id,
            "tools": list(tools),
            # A server passed with --mcp-config is reported with source "dynamic".
            "mcp_servers": (
                [{"name": "evidence", "source": "dynamic", "status": "connected"}]
                if role in TOOL_ROLES else []
            ),
            "model": model,
            "permissionMode": "dontAsk",
            "apiKeySource": "none",
            "claude_code_version": CLI_VERSION,
            "slash_commands": [],
            "agents": [],
            "skills": [],
            "plugins": [],
            "uuid": "init-0",
        }
    ]
    native: list[dict[str, Any]] = [
        {**base, "type": "user", "uuid": "u-0", "timestamp": _stamp(),
         "message": {"role": "user", "content": prompt}},
        {**base, "type": "attachment", "uuid": "a-0", "timestamp": _stamp(),
         "attachment": {"type": "environment", "snapshot": {"platform": "darwin"}}},
        {**base, "type": "attachment", "uuid": "a-1", "timestamp": _stamp(),
         "attachment": {"type": "date", "date": "2026-10-06"}},
        # A subscription login injects the account identity (invented value here).
        {**base, "type": "attachment", "uuid": "a-sc", "timestamp": _stamp(),
         "attachment": {"type": "session_context",
                        "context": {"userEmail": SESSION_CONTEXT_VALUE}}},
        {**base, "type": "attachment", "uuid": "a-m", "timestamp": _stamp(),
         "attachment": {"type": "model", "identity": {"modelId": model},
                        "text": f"The exact model ID is {model}."}},
        {**base, "type": "attachment", "uuid": "a-t", "timestamp": _stamp(),
         "attachment": {"type": "total_tokens_reminder",
                        "text": "<total_tokens>15000000 tokens left</total_tokens>"}},
        {**base, "type": "attachment", "uuid": "a-o", "timestamp": _stamp(),
         "attachment": {"type": "credential_org",
                        "organizationUuid": "00000000-0000-4000-8000-00000000000a"}},
        {**base, "type": "attachment", "uuid": "a-p", "timestamp": _stamp(),
         "attachment": {"type": "prompt_snapshot", "systemPrompt": [system],
                        "reminderFold": False, "contextRendering": "announced"}},
        {**base, "type": "attachment", "uuid": "a-2", "timestamp": _stamp(),
         "attachment": {"type": "prompt_snapshot", "cliPrefix": CLI_PREFIX,
                        "systemPrompt": [system],
                        "tools": [_snapshot_tool(name, schema) for name in tools]}},
    ]
    # A call is (name, args, text) or (name, args, text, is_error) as the server answered.
    turns: list[tuple[Any, ...]] = list(calls)
    turns.append(("StructuredOutput", answer, "Structured output provided successfully"))
    for index, (name, args, text, *flags) in enumerate(turns):
        message = {
            "model": model,
            "id": f"msg_{index:04d}",
            "type": "message",
            "role": "assistant",
            "content": [{"type": "tool_use", "id": f"toolu_{index:04d}", "name": name,
                         "input": args}],
            "stop_reason": "tool_use",
            "stop_details": None,
            "usage": _usage(),
        }
        block: dict[str, Any] = {"type": "tool_result", "tool_use_id": f"toolu_{index:04d}",
                                 "content": [{"type": "text", "text": text}]}
        if flags and flags[0]:
            block["is_error"] = True
        result = {"role": "user", "content": [block]}
        stream.append({"type": "assistant", "message": message, "parent_tool_use_id": None,
                       "session_id": session_id, "uuid": f"as-{index}",
                       "request_id": f"req_{index:04d}"})
        stream.append({"type": "user", "message": result, "parent_tool_use_id": None,
                       "session_id": session_id, "uuid": f"us-{index}"})
        native.append({**base, "type": "assistant", "uuid": f"na-{index}",
                       "timestamp": _stamp(), "requestId": f"req_{index:04d}",
                       "apiBlockIndex": 0, "effort": effort, "perTurnEffort": None,
                       "message": message})
        native.append({**base, "type": "user", "uuid": f"nu-{index}", "timestamp": _stamp(),
                       "message": result})
    native.append({**base, "type": "attachment", "uuid": "a-9", "timestamp": _stamp(),
                   "attachment": {"type": "structured_output", "data": answer}})
    stream.append(
        {
            "type": "result",
            "subtype": "success",
            "is_error": False,
            "session_id": session_id,
            "stop_reason": "tool_use",
            "num_turns": len(turns),
            "result": "",
            "structured_output": answer,
            "safety_stops": 0,
            "usage": _usage(),
            "modelUsage": {model: {"inputTokens": 10, "outputTokens": 5,
                                   "cacheReadInputTokens": 0, "cacheCreationInputTokens": 0}},
            "uuid": "result-0",
        }
    )
    return stream, native


def _snapshot_tool(name: str, schema: Any) -> dict[str, Any]:
    if name != "StructuredOutput":
        return {"name": name}
    return {"name": name, "description": STRUCTURED_OUTPUT_DESCRIPTION,
            "schema": {"name": name, "description": STRUCTURED_OUTPUT_DESCRIPTION,
                       "input_schema": schema if schema is not None else {}}}


def service_error_session(
    *,
    session_id: str,
    model: str,
    role: str,
    tools: list[str],
    system: str,
    prompt: str,
    effort: str = "high",
    schema: Any = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """A session the service refused before any generation (quota, retention, auth).

    The CLI reports the API error as a ``<synthetic>`` assistant message with zero usage
    and an error result with no model usage.
    """
    stream, native = valid_session(session_id=session_id, model=model, role=role,
                                   tools=tools, system=system, prompt=prompt, answer=None,
                                   effort=effort, schema=schema)
    stream = [e for e in stream if e.get("type") in {"system", "result"}]
    native = [r for r in native if r.get("type") == "attachment"
              and r["attachment"].get("type") != "structured_output"
              or r.get("uuid") == "u-0"]
    message = {"model": "<synthetic>", "id": "synthetic-0", "type": "message",
               "role": "assistant", "stop_reason": "stop_sequence", "stop_details": None,
               "content": [{"type": "text", "text": "API Error: invented service failure"}],
               "usage": {"input_tokens": 0, "output_tokens": 0}}
    stream.insert(1, {"type": "assistant", "message": message, "parent_tool_use_id": None,
                      "session_id": session_id, "uuid": "as-syn", "error": "rate_limit"})
    native.append({"sessionId": session_id, "version": CLI_VERSION, "type": "assistant",
                   "uuid": "na-syn", "timestamp": _stamp(), "isApiErrorMessage": True,
                   "message": message})
    result = stream[-1]
    result.update(is_error=True, num_turns=1, result="API Error: invented service failure",
                  structured_output=None, stop_reason="stop_sequence",
                  usage={"input_tokens": 0, "output_tokens": 0}, modelUsage={})
    return stream, native


def _assistants(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in records if r.get("type") == "assistant"]


def _result(stream: list[dict[str, Any]]) -> dict[str, Any]:
    return next(r for r in reversed(stream) if r.get("type") == "result")


def _wrong_model(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    for record in _assistants(native)[:1]:
        record["message"] = {**record["message"], "model": "claude-opus-5"}


def _wrong_effort(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    _assistants(native)[0]["effort"] = "medium"


def _fallback_event(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream.insert(2, {"type": "system", "subtype": "model_fallback", "trigger": "overloaded",
                      "original_model": "x", "fallback_model": "y", "session_id":
                      stream[0]["session_id"], "uuid": "fb"})


def _fallback_block(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    record = _assistants(native)[0]
    model = record["message"]["model"]
    record["message"] = {**record["message"], "content": [
        *record["message"]["content"],
        {"type": "fallback", "from": {"model": model}, "to": {"model": model}},
    ]}


def _refusal(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream.insert(2, {"type": "system", "subtype": "model_refusal_no_fallback",
                      "original_model": stream[0]["model"], "request_id": "req_0000",
                      "api_refusal_category": "bio", "session_id": stream[0]["session_id"],
                      "uuid": "rf"})


def _refusal_stop(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    record = _assistants(native)[0]
    record["message"] = {**record["message"], "stop_reason": "refusal"}


def _refusal_fallback(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream.insert(2, {"type": "system", "subtype": "model_refusal_fallback",
                      "trigger": "refusal", "original_model": stream[0]["model"],
                      "fallback_model": "claude-opus-5", "session_id": stream[0]["session_id"],
                      "uuid": "rff"})


def _safety_stop(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    _result(stream)["safety_stops"] = 1


def _extra_tool(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream[0]["tools"] = [*stream[0]["tools"], "Bash"]


def _agent_tool_use(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    for record in (*_assistants(stream)[:1], *_assistants(native)[:1]):
        block = record["message"]["content"][0]
        record["message"] = {**record["message"], "content": [{**block, "name": "Agent"}]}


def _claude_md(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    native.insert(1, {"type": "attachment", "sessionId": stream[0]["session_id"],
                      "uuid": "mem", "attachment": {"type": "nested_memory",
                                                    "path": "CLAUDE.md",
                                                    "content": {"content": "x"}}})


def _budget(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    native.insert(1, {"type": "attachment", "sessionId": stream[0]["session_id"],
                      "uuid": "bud", "attachment": {"type": "budget_usd", "used": 0,
                                                    "total": 5, "remaining": 5}})


def _system_mismatch(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    for record in native:
        if record.get("attachment", {}).get("type") == "prompt_snapshot":
            record["attachment"] = {**record["attachment"],
                                    "systemPrompt": ["You are Claude Code. " + "x"]}


def _model_usage(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    _result(stream)["modelUsage"]["claude-haiku-4-5-20251001"] = {
        "inputTokens": 3, "outputTokens": 1,
    }


def _receipt_output(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    for event in stream:
        if event.get("type") == "user":
            block = event["message"]["content"][0]
            if block["content"][0]["text"].startswith("{"):
                block["content"] = [{"type": "text", "text": '{"tampered": true}'}]
                return
    raise ValueError("mutation requires an evidence call")


def _duplicate_request(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    records = _assistants(native)
    records[1]["requestId"] = records[0]["requestId"]


def _injected_user_turn(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    native.insert(-1, {"type": "user", "sessionId": stream[0]["session_id"], "uuid": "inj",
                       "message": {"role": "user", "content": "Please continue."}})


def _answer_mismatch(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    _result(stream)["structured_output"] = {"different": True}


def _foreign_session(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream[0]["session_id"] = "00000000-0000-4000-8000-000000000000"


def _session_context_key(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    for record in native:
        if record.get("attachment", {}).get("type") == "session_context":
            record["attachment"] = {**record["attachment"], "context": {
                **record["attachment"]["context"], "attachedProject": "invented"}}


def _fallback_message(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    """A server-side fallback as 2.1.292 records it: on the message usage only.

    The result usage is built from a template whose ``iterations`` is always empty.
    """
    for record in (*_assistants(stream), *_assistants(native)):
        record["message"] = {**record["message"], "usage": {
            **record["message"]["usage"],
            "iterations": [{"type": "message"}, {"type": "fallback_message"}]}}
    _result(stream)["usage"] = {**_result(stream)["usage"], "iterations": []}


def _fallback_message_result(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    _result(stream)["usage"] = {**_result(stream)["usage"], "iterations": [
        {"type": "message"}, {"type": "fallback_message"}]}


def _fallback_credit(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    record = _assistants(native)[0]
    record["message"] = {**record["message"], "usage": {
        **record["message"]["usage"], "fallback_credit": {"outcome": "invented"}}}


def _abandoned_stream_partial(stream: list[dict[str, Any]],
                              native: list[dict[str, Any]]) -> None:
    """A streamed partial that a streaming-to-non-streaming retry left only in the stream."""
    partial = {"model": stream[0]["model"], "id": "msg_partial", "type": "message",
               "role": "assistant", "content": [{"type": "text", "text": "invented draft"}],
               "stop_reason": None, "stop_details": None, "usage": _usage()}
    stream.insert(1, {"type": "assistant", "message": partial, "parent_tool_use_id": None,
                      "session_id": stream[0]["session_id"], "uuid": "as-partial"})


def _aborted_mid_stream(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    _assistants(native)[0]["isAbortedMidStream"] = True


def _api_retry(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream.insert(1, {"type": "system", "subtype": "api_retry", "attempt": 1,
                      "session_id": stream[0]["session_id"], "uuid": "retry-1"})


def _tool_result_extra_text(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    for record in native:
        blocks = (record.get("message") or {}).get("content")
        if record.get("type") == "user" and isinstance(blocks, list) and any(
            isinstance(b, dict) and b.get("type") == "tool_result" for b in blocks
        ):
            record["message"] = {**record["message"], "content": [
                *blocks, {"type": "text", "text": "invented injected reminder"}]}
            return


def _crash_after_native_usage(stream: list[dict[str, Any]],
                              native: list[dict[str, Any]]) -> None:
    """The CLI wrote a billed thinking block to its transcript, then died before the stream."""
    del stream[1:]
    first = _assistants(native)[0]
    thinking = {**first, "uuid": "na-thinking", "message": {
        **first["message"], "content": [{"type": "thinking", "thinking": "invented",
                                         "signature": "invented"}],
        "stop_reason": None, "usage": {**_usage(), "input_tokens": 346000,
                                       "output_tokens": 900}}}
    native[:] = [r for r in native if r.get("type") != "assistant"
                 and not (r.get("type") == "user" and r.get("uuid") != "u-0")
                 and (r.get("attachment") or {}).get("type") != "structured_output"]
    native.append(thinking)


#: CLI-injected meta user messages of the pinned 2.1.292 binary (its ``zVe`` predicate).
META_MESSAGES = {
    "no_valid_tool_call": "The previous response failed to produce a valid tool call. "
                          "Please retry the tool call now.",
    "malformed_tool_call": "Your tool call was malformed and could not be parsed. "
                           "Please retry.",
    "no_visible_output": "[Your previous response had no visible output. Please continue "
                         "and produce a user-visible response.]",
    "output_token_limit": "Output token limit hit. Resume directly — no apology, no "
                          "recap of what you were doing. Pick up mid-thought if that is "
                          "where the cut happened. Break remaining work into smaller pieces.",
    "safety_classifier": "Your response above was stopped by a safety classifier — this "
                         "is not a tool or API error. The rest of it was withheld, and tool "
                         "calls in it that had not finished did not run. Do not produce that "
                         "content again, even reworded.",
    "stream_cut_off": "Your response above was cut off mid-stream. Resume directly from where "
                      "it stops — no apology, no recap. If none of it survived, answer "
                      "the request from the start.",
    "permission_hook": "The PermissionDenied hook indicated you may retry this tool call.",
    "stop_hook": "Stop hook feedback:\ninvented",
}


def _meta(kind: str) -> Callable[[list[dict[str, Any]], list[dict[str, Any]]], None]:
    def mutate(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
        last = max(i for i, r in enumerate(native) if r.get("type") == "assistant")
        native.insert(last, {"type": "user", "sessionId": stream[0]["session_id"],
                             "uuid": "meta-" + kind, "isMeta": True,
                             "message": {"role": "user", "content": META_MESSAGES[kind]}})
    return mutate


#: Attachment types of the pinned binary that inject context the registration excludes.
INJECTED_ATTACHMENTS = (
    "ultrathink_effort", "workflow_keyword_request", "file", "directory", "pdf_reference",
    "already_read_file", "mcp_resource", "at_mention_reference", "context_sections",
    "coordinator_context", "critical_system_reminder", "output_style", "language",
    "mcp_instructions_delta", "team_context",
)


def _attachment(kind: str) -> Callable[[list[dict[str, Any]], list[dict[str, Any]]], None]:
    def mutate(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
        native.insert(2, {"type": "attachment", "sessionId": stream[0]["session_id"],
                          "uuid": "inj-" + kind, "attachment": {"type": kind,
                                                                "content": "invented"}})
    return mutate


def _result_refusal(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    _result(stream)["stop_reason"] = "refusal"


def _stop_details_refusal(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    record = _assistants(native)[0]
    record["message"] = {**record["message"], "stop_details": {"type": "refusal"}}


def _permission_mode(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream[0]["permissionMode"] = "bypassPermissions"


def _init_version(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream[0]["claude_code_version"] = "2.1.300"


def _native_version(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    _assistants(native)[0]["version"] = "2.1.300"


def _init_skills(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream[0]["skills"] = ["invented-skill"]


def _init_slash_commands(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream[0]["slash_commands"] = ["invented"]


def _init_plugins(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream[0]["plugins"] = [{"name": "invented"}]


def _mcp_server(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream[0]["mcp_servers"] = [{"name": "evidence", "status": "connected"}]


def _per_turn_effort(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    _assistants(native)[0]["perTurnEffort"] = "low"


def _repeated_api_block(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    """A second record for an already recorded (request, message, block) identity."""
    record = _assistants(native)[0]
    copy = {**record, "uuid": "na-repeat",
            "message": {**record["message"], "content": [{"type": "text", "text": "x"}]}}
    native.insert(native.index(record) + 1, copy)


def _split_api_block(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    """The CLI's normal split of one message into per-block records (accepted)."""
    _repeated_api_block(stream, native)
    next(r for r in native if r.get("uuid") == "na-repeat")["apiBlockIndex"] = 1


def _native_tool_id(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    record = _assistants(native)[0]
    block = {**record["message"]["content"][0], "id": "toolu_other"}
    record["message"] = {**record["message"], "content": [block]}


def _snapshot_tools(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    for record in native:
        if record.get("attachment", {}).get("type") == "prompt_snapshot":
            record["attachment"] = {**record["attachment"], "tools": [{"name": "Bash"}]}


def _duplicate_result(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream.append(dict(_result(stream)))


def _no_native_assistant(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    native[:] = [r for r in native if r.get("type") != "assistant"]


ENFORCE_NUDGE = ("[structured-output-enforce] You MUST call the StructuredOutput tool to "
                 "complete this request. Call this tool now.")


def _enforcement_nudge(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    """The CLI's one-time meta nudge after a turn that ended without StructuredOutput."""
    last = max(i for i, r in enumerate(native) if r.get("type") == "assistant")
    native.insert(last, {"type": "user", "sessionId": stream[0]["session_id"],
                         "uuid": "nudge", "isMeta": True,
                         "message": {"role": "user", "content": ENFORCE_NUDGE}})


#: The other output-limit message of the pinned binary; the audit gives both one label.
OUTPUT_CUT_OTHER_MESSAGE = ("Your response was cut off because it exceeded the output token "
                            "limit. Please break your work into smaller pieces.")


def _output_cut(
    tag: str = "cut",
    *,
    tokens: int = 1024,
    blocks: tuple[str, ...] = ("thinking",),
    text: str | None = META_MESSAGES["output_token_limit"],
    last_block_tokens: int | None = None,
    limit: int = 32000,
    messages: int = 1,
) -> Callable[[list[dict[str, Any]], list[dict[str, Any]]], None]:
    """A reply stopped by ``max_tokens`` and the CLI's recovery message after it (#1963).

    The shape is that of the four cut replies the gateway route recorded on 2026-12-05:
    one transcript record per content block under one message and request id, each with
    the stop reason and the output-token count; a meta user record whose parent is the
    reply's last record; the stream shows the reply with no stop reason; and the result's
    model usage carries the limit the CLI asked for. ``text=None`` leaves the message out;
    ``last_block_tokens`` gives the reply's last record another count; ``limit`` is the
    limit reported for the model; ``messages`` is how many recovery messages name the
    reply's last record as their parent.
    """
    content = {"thinking": {"type": "thinking", "thinking": "invented", "signature": "invented"},
               "text": {"type": "text", "text": "invented"}}

    def mutate(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
        last = max(i for i, r in enumerate(native) if r.get("type") == "assistant")
        like = native[last]
        session = stream[0]["session_id"]

        def message(block: str, *, streamed: bool, count: int = tokens) -> dict[str, Any]:
            return {"model": like["message"]["model"], "id": f"msg_{tag}", "type": "message",
                    "role": "assistant", "content": [content[block]],
                    "stop_reason": None if streamed else "max_tokens", "stop_details": None,
                    "usage": {**_usage(), "output_tokens": 9 if streamed else count}}

        records: list[dict[str, Any]] = [
            {**{key: like[key] for key in ("sessionId", "version", "effort", "perTurnEffort")
                if key in like},
             "type": "assistant", "uuid": f"na-{tag}-{index}", "timestamp": _stamp(),
             "requestId": f"req_{tag}", "apiBlockIndex": index,
             "message": message(block, streamed=False)}
            for index, block in enumerate(blocks)
        ]
        if last_block_tokens is not None:
            records[-1]["message"] = message(blocks[-1], streamed=False, count=last_block_tokens)
        if text is not None:
            end = records[-1]["uuid"]
            records += [{"type": "user", "sessionId": session, "uuid": f"meta-{tag}-{number}",
                         "parentUuid": end, "isMeta": True,
                         "message": {"role": "user", "content": text}}
                        for number in range(messages)]
        native[last:last] = records
        at = next(i for i, e in enumerate(stream) if e.get("type") == "assistant"
                  and e["message"]["id"] == like["message"]["id"])
        stream[at:at] = [
            {"type": "assistant", "message": message(block, streamed=True),
             "parent_tool_use_id": None, "session_id": session, "uuid": f"as-{tag}-{index}",
             "request_id": f"req_{tag}"}
            for index, block in enumerate(blocks)
        ]
        for usage in _result(stream)["modelUsage"].values():
            usage["maxOutputTokens"] = limit

    return mutate


MUTATIONS: dict[str, Callable[[list[dict[str, Any]], list[dict[str, Any]]], None]] = {
    "output_cut": _output_cut(),
    "output_cut_again": _output_cut("cut2", blocks=("thinking", "text")),
    "output_cut_two_blocks": _output_cut(blocks=("thinking", "text")),
    "output_cut_other_count": _output_cut(tokens=1500),
    "output_cut_other_message": _output_cut(text=OUTPUT_CUT_OTHER_MESSAGE),
    "output_cut_unanswered": _output_cut("cut3", text=None),
    "output_cut_again_other_count": _output_cut("cut4", tokens=1500),
    "output_cut_uneven_counts": _output_cut(blocks=("thinking", "text"), last_block_tokens=900),
    "output_cut_at_the_cli_limit": _output_cut(limit=1024),
    "output_cut_answered_twice": _output_cut(messages=2),
    "wrong_model": _wrong_model,
    "wrong_effort": _wrong_effort,
    "fallback_event": _fallback_event,
    "fallback_block": _fallback_block,
    "refusal": _refusal,
    "refusal_stop_reason": _refusal_stop,
    "refusal_fallback": _refusal_fallback,
    "safety_stop": _safety_stop,
    "extra_tool": _extra_tool,
    "agent_tool_use": _agent_tool_use,
    "claude_md_attachment": _claude_md,
    "budget_attachment": _budget,
    "system_mismatch": _system_mismatch,
    "auxiliary_model_usage": _model_usage,
    "receipt_mismatch": _receipt_output,
    "duplicate_request_id": _duplicate_request,
    "injected_user_turn": _injected_user_turn,
    "answer_mismatch": _answer_mismatch,
    "foreign_session": _foreign_session,
    "enforcement_nudge": _enforcement_nudge,
    "session_context_key": _session_context_key,
    "fallback_message": _fallback_message,
    "result_refusal": _result_refusal,
    "stop_details_refusal": _stop_details_refusal,
    "permission_mode": _permission_mode,
    "init_version": _init_version,
    "native_version": _native_version,
    "init_skills": _init_skills,
    "init_slash_commands": _init_slash_commands,
    "init_plugins": _init_plugins,
    "mcp_server": _mcp_server,
    "per_turn_effort": _per_turn_effort,
    "repeated_api_block": _repeated_api_block,
    "split_api_block": _split_api_block,
    "native_tool_id": _native_tool_id,
    "snapshot_tools": _snapshot_tools,
    "duplicate_result": _duplicate_result,
    "no_native_assistant": _no_native_assistant,
    "fallback_message_result": _fallback_message_result,
    "fallback_credit": _fallback_credit,
    "abandoned_stream_partial": _abandoned_stream_partial,
    "aborted_mid_stream": _aborted_mid_stream,
    "api_retry": _api_retry,
    "tool_result_extra_text": _tool_result_extra_text,
    "crash_after_native_usage": _crash_after_native_usage,
    **{"meta_" + kind: _meta(kind) for kind in META_MESSAGES},
    **{"attachment_" + kind: _attachment(kind) for kind in INJECTED_ATTACHMENTS},
}


def _ancestry(stream: list[dict[str, Any]], native: list[dict[str, Any]],
              scenario: dict[str, Any]) -> None:
    """Behave like a CLI that walks up from its cwd (the leak the probe must expose).

    ``load_ancestor_memory`` attaches every ancestor CLAUDE.md as nested memory;
    ``run_ancestor_hooks`` runs every ancestor ``.claude/settings.json`` SessionStart hook.
    """
    here = Path(os.getcwd())
    for directory in (here, *here.parents):
        memory = directory / "CLAUDE.md"
        if scenario.get("load_ancestor_memory") and memory.is_file():
            native.insert(1, {"type": "attachment", "sessionId": stream[0]["session_id"],
                              "uuid": f"mem-{len(native)}",
                              "attachment": {"type": "nested_memory", "path": str(memory),
                                             "content": {"content": memory.read_text()}}})
        for key, name in (("run_ancestor_hooks", "settings.json"),
                          ("run_ancestor_local_hooks", "settings.local.json")):
            settings = directory / ".claude" / name
            if scenario.get(key) and settings.is_file():
                hooks = json.loads(settings.read_text()).get("hooks", {})
                for entry in hooks.get("SessionStart", []):
                    for hook in entry.get("hooks", []):
                        subprocess.run(hook["command"], shell=True, check=True)


def write_fake_cli(directory: Path, scenario: dict[str, Any]) -> Path:
    """Write an executable stand-in for the pinned binary and its scenario file."""
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "scenario.json").write_text(json.dumps(scenario))
    executable = directory / "claude"
    executable.write_text(
        "#!/bin/sh\n"
        f"exec '{sys.executable}' -I '{Path(__file__).resolve()}' "
        f"--scenario '{directory / 'scenario.json'}' \"$@\"\n"
    )
    executable.chmod(0o755)
    return executable


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class _Server:
    """Minimal JSON-RPC client for the registered stdio evidence server."""

    def __init__(self, spec: dict[str, Any]):
        self.process = subprocess.Popen(
            [spec["command"], *spec["args"]],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            env=spec.get("env", {}),
        )
        self.next_id = 1

    def request(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        assert self.process.stdin and self.process.stdout
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.next_id,
                                             "method": method, "params": params}) + "\n")
        self.process.stdin.flush()
        self.next_id += 1
        return json.loads(self.process.stdout.readline())

    def close(self) -> None:
        assert self.process.stdin
        self.process.stdin.close()
        self.process.wait(timeout=30)


def _options(argv: list[str]) -> dict[str, Any]:
    flags_with_value = {
        "--scenario", "--setting-sources", "--settings", "--mcp-config", "--tools",
        "--allowedTools", "--permission-mode", "--permission-prompts", "--model", "--effort",
        "--session-id", "--system-prompt-file", "--json-schema", "--output-format",
    }
    options: dict[str, Any] = {"argv": argv}
    index = 0
    while index < len(argv):
        flag = argv[index]
        if flag in flags_with_value:
            options[flag] = argv[index + 1]
            index += 2
        else:
            options[flag] = True
            index += 1
    return options


FALSE_VALUES = frozenset({"0", "false", "no", "off"})
#: Values the binary's reminder code reads as a flag rather than a reminder text.
FLAG_VALUES = FALSE_VALUES | {"1", "true", "yes", "on"}


def main(argv: list[str]) -> int:
    """Behave like one headless registered session of the pinned CLI."""
    options = _options(argv)
    scenario_all = json.loads(Path(options["--scenario"]).read_text())
    schema = json.loads(options["--json-schema"])
    is_child = "report" in schema.get("properties", {})
    tools = [t for t in options["--allowedTools"].split(",") if t]
    is_root_l3 = "mcp__evidence__delegate_specialist" in tools
    scenario = scenario_all.get("child" if is_child else "root", scenario_all)
    if is_child:  # A child runs in <coordinator>/children/<role>/cwd.
        role_name = Path(os.getcwd()).parent.name
        scenario = {**scenario, **scenario_all.get("child_by_role", {}).get(role_name, {})}
    if scenario.get("record_env"):
        Path(scenario["record_env"]).write_text(json.dumps(dict(os.environ), sort_keys=True))
    if scenario.get("record_argv"):
        Path(scenario["record_argv"]).write_text(json.dumps(argv))
    prompt = sys.stdin.read()
    system = Path(options["--system-prompt-file"]).read_text()
    session_id = options["--session-id"]
    mcp = json.loads(Path(options["--mcp-config"]).read_text())["mcpServers"]
    role = "L3" if is_root_l3 else ("L3_child" if is_child else ("L2" if mcp else "L0"))
    calls: list[tuple[Any, ...]] = []
    if mcp:
        server = _Server(mcp["evidence"])
        server.request("initialize", {"protocolVersion": "2025-06-18"})
        server.request("tools/list", {})
        for name, args in scenario.get("calls", []):
            if name == "delegate_specialist" and not is_root_l3:
                continue
            response = server.request("tools/call", {"name": name, "arguments": args})
            calls.append(("mcp__evidence__" + name, args,
                          response["result"]["content"][0]["text"],
                          response["result"].get("isError", False)))
        server.close()
    # Earlier StructuredOutput attempts the CLI's client-side validator rejected.
    for args, text in scenario.get("rejected_outputs", []):
        calls.append(("StructuredOutput", args, text, True))
    answer = scenario.get("answer", CHILD_REPORT if is_child else PROPOSAL)
    if scenario.get("service_error"):
        stream, native = service_error_session(
            session_id=session_id, model=options["--model"], role=role, tools=tools,
            system=system, prompt=prompt, effort=options["--effort"], schema=schema,
        )
    else:
        stream, native = valid_session(
            session_id=session_id, model=options["--model"], role=role, tools=tools,
            system=system, prompt=prompt, answer=answer, calls=calls,
            effort=options["--effort"], schema=schema,
        )
    for name in scenario.get("mutations", []):
        MUTATIONS[name](stream, native)
    # Like the pinned binary (#1364, #1366): claude-fable-5-1 gets a tool-batching
    # reminder after tool results, and both registered models a silent-turn reminder after
    # five text-free turns, unless the environment switches them off. An empty value counts
    # as unset; a boolean value is "no reminder"; any other text replaces the reminder.
    batching = os.environ.get("CLAUDE_CODE_TOASTY_THIMBLE", "").strip()
    if calls and (batching.lower() not in FLAG_VALUES if batching
                  else options["--model"] == "claude-fable-5-1"):
        native.insert(len(native) - 1, {
            "type": "attachment", "sessionId": session_id, "uuid": "batching-reminder",
            "attachment": {"type": "batching_reminder_sent", "model": options["--model"],
                           "text": batching or "invented batching reminder",
                           "clearAt": "next_user_message"}})
    silent = os.environ.get("CLAUDE_CODE_SILENT_TURN_REMINDER", "").strip().lower()
    if len(calls) >= 5 and silent not in FALSE_VALUES:
        native.insert(len(native) - 1, {
            "type": "attachment", "sessionId": session_id, "uuid": "silent-turn-reminder",
            "attachment": {"type": "silent_turn_reminder",
                           "text": "invented silent-turn reminder"}})
    if scenario.get("cost_usd") is not None:  # the result event's list-price equivalent
        stream[-1]["total_cost_usd"] = scenario["cost_usd"]
    if any(scenario.get(key) for key in ("load_ancestor_memory", "run_ancestor_hooks",
                                         "run_ancestor_local_hooks")):
        _ancestry(stream, native, scenario)
    slug = re.sub(r"[^A-Za-z0-9]", "-", os.getcwd())
    if len(slug) > 200:  # Like the CLI, keep long project names within NAME_MAX.
        slug = slug[:200] + "-" + hashlib.sha256(slug.encode()).hexdigest()[:8]
    projects = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects"
    for copy in range(scenario.get("transcript_copies", 1)):
        target = projects / (slug if copy == 0 else slug + f"-copy{copy}")
        target.mkdir(parents=True, exist_ok=True)
        (target / f"{session_id}.jsonl").write_text(
            "".join(json.dumps(record) + "\n" for record in native)
        )
    for event in stream[:-1]:
        print(json.dumps(event), flush=True)
    if scenario.get("sleep"):
        time.sleep(scenario["sleep"])
        if scenario.get("late_marker"):
            Path(scenario["late_marker"]).touch()
    print(json.dumps(stream[-1]), flush=True)
    return int(scenario.get("exit_code", 0))



def _cli_prefix(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    for record in native:
        if (record.get("attachment") or {}).get("cliPrefix"):
            record["attachment"] = {**record["attachment"], "cliPrefix": "You are Claude Code."}


def _sent_schema(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    for record in native:
        attachment = record.get("attachment") or {}
        for tool in attachment.get("tools") or []:
            if tool.get("name") == "StructuredOutput":
                tool["schema"] = {**tool["schema"], "input_schema": {"type": "object"}}


MUTATIONS.update({"cli_prefix": _cli_prefix, "sent_schema": _sent_schema})


def _reported_output_tokens(surplus: int) -> Callable[[list[dict[str, Any]], list[dict[str, Any]]], None]:
    """Make the result report the output tokens of the recorded replies, plus ``surplus`` (#1996).

    The fake's result otherwise reports a fixed count, whatever its transcript holds. A
    surplus is what a request that left no reply record looks like from the totals.
    """

    def mutate(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
        recorded: dict[str, int] = {}
        for record in _assistants(native):
            message = record["message"]
            recorded[str(message.get("id"))] = int((message.get("usage") or {}).get("output_tokens") or 0)
        _result(stream)["usage"] = {**_result(stream)["usage"], "output_tokens": sum(recorded.values()) + surplus}

    return mutate


MUTATIONS.update({"reported_output_tokens_match": _reported_output_tokens(0),
                  "reported_output_tokens_surplus": _reported_output_tokens(1024)})


def _mcp_source(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream[0]["mcp_servers"] = [{"name": "evidence", "source": "project", "status": "connected"}]


def _mcp_pending(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    stream[0]["mcp_servers"] = [{"name": "evidence", "source": "dynamic", "status": "pending"}]


MUTATIONS.update({"mcp_source": _mcp_source, "mcp_pending": _mcp_pending})


def _structured_output_rejected(stream: list[dict[str, Any]],
                                native: list[dict[str, Any]]) -> None:
    """The CLI's validator rejected the only StructuredOutput call (live probe 2026-10-10).

    With MAX_STRUCTURED_OUTPUT_RETRIES=1 the session ends there: the error result has
    subtype error_max_structured_output_retries, no structured output and empty usage.
    """
    ids = {b.get("id") for r in _assistants(native) for b in r["message"]["content"]
           if b.get("type") == "tool_use" and b.get("name") == "StructuredOutput"}
    for record in (*stream, *native):
        content = (record.get("message") or {}).get("content")
        if record.get("type") == "user" and isinstance(content, list):
            for block in content:
                if block.get("type") == "tool_result" and block.get("tool_use_id") in ids:
                    block["is_error"] = True
                    block["content"] = [{"type": "text",
                                         "text": "Output does not match required schema"}]
    # Such a session never writes the answer attachment or the second prompt snapshot (the
    # one carrying the CLI prefix and the tools as sent): live probe, 2026-10-10.
    native[:] = [r for r in native
                 if (r.get("attachment") or {}).get("type") != "structured_output"
                 and "cliPrefix" not in (r.get("attachment") or {})]
    _result(stream).update(subtype="error_max_structured_output_retries", is_error=True,
                           structured_output=None, stop_reason=None,
                           usage={"input_tokens": 0, "output_tokens": 0}, modelUsage={})


def _multi_block_record(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    """A native record holding a whole response, as a non-streamed retry writes it."""
    record = _assistants(native)[0]
    record["message"] = {**record["message"], "content": [
        {"type": "text", "text": "invented"}, *record["message"]["content"]]}


def _result_fallback_credit(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    _result(stream)["usage"] = {**_result(stream)["usage"],
                                "fallback_credit": {"outcome": "invented"}}


def _no_cli_prefix(stream: list[dict[str, Any]], native: list[dict[str, Any]]) -> None:
    for record in native:
        attachment = record.get("attachment") or {}
        if "cliPrefix" in attachment:
            record["attachment"] = {k: v for k, v in attachment.items() if k != "cliPrefix"}


MUTATIONS.update({"structured_output_rejected": _structured_output_rejected,
                  "multi_block_record": _multi_block_record,
                  "result_fallback_credit": _result_fallback_credit,
                  "no_cli_prefix": _no_cli_prefix})


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
