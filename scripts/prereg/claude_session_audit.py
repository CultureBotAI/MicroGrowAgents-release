"""Certify one Claude Code session from its stream, native transcript and server receipts.

The audit, not the CLI switches, is the no-fallback and isolation guarantee. It runs
before any schema validation. A session is a REFUSAL when the stream or transcript shows
a refusal (refusal stop reason, refusal fallback or no-fallback event, positive
``safety_stops``, the CLI's safety-classifier stop message); refusals are terminal and
reported separately. Otherwise any of the registered rejection rules makes it
INVALID_TRACE. Only the policy's ``audit.auxiliary_models_allowed`` list can admit a
second model in ``modelUsage``, and only ``audit.attachment_types_allowed`` admits an
attachment type (an allowlist, so an attachment the pinned binary adds for an at-sign
file mention, a keyword or any other injected context is rejected, #1338).

``violations`` lists the errors that breach the registered treatment whatever else
happened (a fallback, another model or effort, an unregistered tool, attachment, meta
message or session-context key, an aborted or abandoned response). The launcher lets
them decide INVALID_TRACE even when the CLI also failed (#1340).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any, Mapping

from codex_runtime import value_hash

EVIDENCE_PREFIX = "mcp__evidence__"
SYNTHETIC_MODEL = "<synthetic>"
#: Errors that only record something missing, as a CLI or service failure before any
#: generation leaves it. Only these may accompany a retryable zero-usage BLOCKED_SERVICE;
#: any other audit error is a violation and makes the session INVALID_TRACE.
NO_INIT_OR_RESULT = "stream lacks the init or result event"
NO_ASSISTANT = "native transcript has no assistant record"
NO_SNAPSHOT = "native transcript has no prompt snapshot"
NO_PREFIX = "prompt snapshot lacks the CLI prefix"
NO_SENT_SCHEMA = "prompt snapshot lacks the StructuredOutput schema as sent"
NO_USER_TURN = "native transcript has no user turn"
NO_MODEL_USAGE = "modelUsage lacks the registered model"
SYNTHETIC_RECORD = "synthetic (non-model) assistant record"
#: The CLI's one-time meta nudge after a turn that ended without StructuredOutput
#: (pinned 2.1.292 binary). It is in-session feedback, never a registered task turn.
ENFORCEMENT_NUDGE = (
    "[structured-output-enforce] You MUST call the StructuredOutput tool to complete this "
    "request. Call this tool now."
)
ABSENCE_ERRORS = frozenset(
    {NO_INIT_OR_RESULT, NO_ASSISTANT, NO_SNAPSHOT, NO_USER_TURN, NO_MODEL_USAGE,
     SYNTHETIC_RECORD, NO_PREFIX, NO_SENT_SCHEMA}
)
#: Meta user messages the pinned 2.1.292 CLI injects to continue a session (its ``zVe``
#: list), matched by their fixed opening words (#1340). An output-recovery message is
#: in-session feedback on the model's output (INVALID_OUTPUT, as the enforcement nudge);
#: the safety-classifier stop is refusal evidence; a stream-recovery continuation is a
#: runtime fallback; any other meta message is an unregistered runtime feature.
META_OUTPUT_RECOVERY = {
    "[structured-output-enforce]": "structured-output enforcement nudge",
    "The previous response failed to produce a valid tool call.": "no valid tool call",
    "Your tool call was malformed and could not be parsed.": "malformed tool call",
    "[Your previous response had no visible output.": "no visible output",
    "Output token limit hit.": "output token limit",
    "Your response was cut off because it exceeded the output token limit.":
        "output token limit",
}
META_SAFETY_STOP = "Your response above was stopped by a safety classifier"
META_STREAM_RECOVERY = "Your response above was cut off mid-stream"
FALLBACK_ITERATION = "fallback_message usage iteration"
REFUSAL_EVENTS = frozenset({"model_refusal_fallback", "model_refusal_no_fallback"})
#: Registered rejection class (policy ``audit.reject``) -> attachment types it covers.
REJECTED_ATTACHMENTS: dict[str, re.Pattern[str]] = {
    "memory_or_claude_md_attachment": re.compile(r"memor|claude_?md|^instructions$"),
    "hook_attachment": re.compile(r"hook"),
    "skill_attachment": re.compile(r"skill"),
    "budget_attachment": re.compile(r"budget"),
    "tool_search_attachment": re.compile(r"tool_search|deferred_tool"),
}


def _text(content: Any) -> str | None:
    """Return the text of a string or single-text-block message/tool-result content."""
    if isinstance(content, str):
        return content
    if (
        isinstance(content, list)
        and len(content) == 1
        and isinstance(content[0], dict)
        and content[0].get("type") == "text"
    ):
        text = content[0].get("text")
        return text if isinstance(text, str) else None
    return None


def _blocks(record: Mapping[str, Any]) -> list[dict[str, Any]]:
    content = (record.get("message") or {}).get("content")
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def _tool_results(record: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [b for b in _blocks(record) if b.get("type") == "tool_result"]


def _is_refusal(message: Mapping[str, Any]) -> bool:
    return message.get("stop_reason") == "refusal" or (
        isinstance(message.get("stop_details"), dict)
        and message["stop_details"].get("type") == "refusal"
    )


def stream_refusals(stream: list[dict[str, Any]]) -> list[str]:
    """Refusal evidence visible in the stream alone (no native transcript needed).

    The launcher applies this even when the native audit cannot run (a missing or
    duplicated transcript), so a refusal is never reported as a trace failure.
    """
    refusals: list[str] = []
    for event in stream:
        subtype = str(event.get("subtype", ""))
        if event.get("type") == "system" and subtype in REFUSAL_EVENTS:
            refusals.append(subtype + " event")
        elif event.get("type") == "assistant" and _is_refusal(event.get("message") or {}):
            refusals.append("refusal stop_reason")
        elif event.get("type") == "result":
            if (event.get("safety_stops") or 0) > 0:
                refusals.append("safety_stops reported by the CLI")
            if event.get("stop_reason") == "refusal":
                refusals.append("final result refusal stop_reason")
    return list(dict.fromkeys(refusals))


def transcript_refusals(native: list[dict[str, Any]]) -> list[str]:
    """Refusal evidence in a native transcript, read however much of it could be read.

    The launcher applies this to a leniently read transcript, so a refusal survives a
    truncated last line or receipts file after a kill (second review round, R1 #2).
    """
    refusals: list[str] = []
    for record in native:
        message = record.get("message") or {}
        if record.get("type") == "assistant" and _is_refusal(message):
            refusals.append("refusal stop_reason")
        if record.get("type") == "user" and record.get("isMeta") is True and str(
            _text(message.get("content")) or ""
        ).startswith(META_SAFETY_STOP):
            refusals.append("CLI safety classifier stop message")
    return list(dict.fromkeys(refusals))


def _assistant_checks(
    records: list[dict[str, Any]], model: str, refusals: list[str], violations: list[str]
) -> None:
    for record in records:
        message = record.get("message") or {}
        if _is_refusal(message):
            refusals.append("refusal stop_reason")
        elif message.get("model") != model:
            violations.append("assistant record model differs from the registered model")
        if any(b.get("type") == "fallback" for b in _blocks(record)):
            violations.append("fallback block in an assistant record")
        raw_usage = message.get("usage")
        usage: dict[str, Any] = raw_usage if isinstance(raw_usage, dict) else {}
        # 2.1.292 records a server-side fallback on the message usage (#1337).
        if any(isinstance(row, dict) and row.get("type") == "fallback_message"
               for row in usage.get("iterations") or []):
            violations.append(FALLBACK_ITERATION)
        if usage.get("fallback_credit") is not None:
            violations.append("fallback_credit in an assistant message usage")
        if record.get("isAbortedMidStream") is True:
            violations.append("aborted mid-stream assistant record")


def _init_checks(
    init: Mapping[str, Any],
    *,
    model: str,
    cli_version: str,
    allowed: list[str],
    tool_role: bool,
    errors: list[str],
    servers_required: list[dict[str, Any]],
) -> None:
    """Registered identity, login, permission, tool and MCP facts of the init event.

    Every failure here is a violation of the registered treatment.
    """
    if init.get("model") != model:
        errors.append("init model differs from the registered model")
    if init.get("claude_code_version") != cli_version:
        errors.append("Claude Code version differs from registration")
    if init.get("apiKeySource") != "none":
        errors.append("session did not use the registered subscription login (API key source)")
    if init.get("permissionMode") != "dontAsk":
        errors.append("permission mode differs from registration")
    tools = init.get("tools")
    if not isinstance(tools, list) or len(set(tools)) != len(tools) or set(tools) != set(allowed):
        errors.append("init tool list differs from the registered tool set")
    servers = init.get("mcp_servers")
    if tool_role:
        if servers != servers_required:
            errors.append("evidence server is not the only, connected MCP server")
    elif servers != []:
        errors.append("L0/L1 must not load an MCP server")
    # Agent definitions are listed even with no Agent tool (v1 init events); the tool
    # list above is what excludes native subagents, and the names are recorded.
    for key in ("slash_commands", "skills", "plugins"):
        if init.get(key):
            errors.append(f"init exposes unregistered {key}")


def audit_session(
    stream: list[dict[str, Any]],
    native: list[dict[str, Any]],
    receipts: list[dict[str, Any]],
    *,
    session_id: str,
    model: str,
    effort: str,
    cli_version: str,
    role: str,
    system: str,
    prompt: str,
    answer: Any,
    policy: Mapping[str, Any],
    schema: Any = None,
    native_complete: bool = True,
) -> dict[str, Any]:
    """Return errors, refusals and payload-free certification facts for one session.

    ``answer`` is None when the CLI produced no structured output; the trace is still
    audited so that a schema retry is allowed only after a valid native execution.
    ``schema`` is the session's answer schema; when given, the StructuredOutput tool as
    the prompt snapshot recorded it must carry it unchanged (#1341). ``native_complete``
    is False when the native transcript lost a line: a stream message missing from it
    then proves nothing, so the stream-only rule is not applied (#1357).
    """
    errors: list[str] = []
    violations: list[str] = []
    refusals: list[str] = []
    allowed = list(policy["allowed_tools"][role])
    auxiliary = list(policy["audit"]["auxiliary_models_allowed"])
    tool_role = role in {"L2", "L3", "L3_child"}

    # One fresh session, identified by the host-assigned id, everywhere.
    inits = [e for e in stream if e.get("type") == "system" and e.get("subtype") == "init"]
    results = [e for e in stream if e.get("type") == "result"]
    if len(inits) > 1 or len(results) > 1:
        errors.append("stream requires exactly one init and one result event")
    elif not inits or not results:
        errors.append(NO_INIT_OR_RESULT)
    if any(e.get("session_id") not in (None, session_id) for e in stream) or any(
        r.get("sessionId") not in (None, session_id) for r in native
    ):
        violations.append("record from another session than the host-assigned session id")
    init = inits[0] if inits else {}
    result = results[-1] if results else {}
    if any(event.get("session_id") != session_id for event in (*inits[:1], *results[-1:])):
        violations.append("init/result session id differs from the host-assigned session id")
    if any(r.get("version") not in (None, cli_version) for r in native):
        violations.append("Claude Code version differs from registration")
    if inits:  # A CLI that failed before its init event is judged by what it did write.
        _init_checks(init, model=model, cli_version=cli_version, allowed=allowed,
                     tool_role=tool_role, errors=violations,
                     servers_required=list(policy["mcp"]["required_in_init"]))

    # Model identity, effort, fallbacks and refusals.
    native_all = [r for r in native if r.get("type") == "assistant"]
    stream_all = [e for e in stream if e.get("type") == "assistant"]
    synthetic = [r for r in (*native_all, *stream_all)
                 if (r.get("message") or {}).get("model") == SYNTHETIC_MODEL]
    marked = {id(r) for r in synthetic}
    native_assistants = [r for r in native_all if id(r) not in marked]
    stream_assistants = [e for e in stream_all if id(e) not in marked]
    if synthetic:
        errors.append(SYNTHETIC_RECORD)
        refusals.extend("refusal stop_reason" for r in synthetic
                        if _is_refusal(r.get("message") or {}))
    if not native_assistants:
        errors.append(NO_ASSISTANT)
    _assistant_checks(native_assistants, model, refusals, violations)
    _assistant_checks(stream_assistants, model, refusals, violations)
    for record in native_assistants:
        if record.get("effort") != effort or record.get("perTurnEffort") not in (None, effort):
            violations.append("assistant record effort differs from the registered effort")
        # A streamed response is written one content block per record; a record holding
        # several is a non-streamed response (the runtime fallback, second round R1 #10).
        if len(_blocks(record)) > 1:
            violations.append("native assistant record holds more than one content block "
                              "(a non-streamed response)")
    # A streaming-to-non-streaming retry leaves the abandoned partial only in the stream;
    # a CLI that died after writing its transcript leaves a message only there (#1337).
    stream_ids = {(e.get("message") or {}).get("id") for e in stream_assistants}
    native_ids = {(r.get("message") or {}).get("id") for r in native_assistants}
    if native_assistants and native_complete and stream_ids - native_ids:
        violations.append("stream and native assistant messages differ: a stream-only "
                          "message (abandoned partial response)")
    if native_ids - stream_ids:
        errors.append("stream and native assistant messages differ: a native-only message")
    refusals.extend(stream_refusals(stream))
    refusals.extend(transcript_refusals(native))
    for event in stream:
        subtype = str(event.get("subtype", ""))
        if "fallback" in subtype and not (
            event.get("type") == "system" and subtype in REFUSAL_EVENTS
        ):
            violations.append(subtype + " event")
    if any(
        isinstance(row, dict) and row.get("type") == "fallback_message"
        for row in (result.get("usage") or {}).get("iterations") or []
    ):
        violations.append(FALLBACK_ITERATION)
    if (result.get("usage") or {}).get("fallback_credit") is not None:
        violations.append("fallback_credit in the result usage")
    model_usage = result.get("modelUsage") or {}
    extra = sorted(set(model_usage) - {model})
    if set(extra) - set(auxiliary):
        violations.append("modelUsage keys differ from the registered model")
    elif model not in model_usage:
        errors.append(NO_MODEL_USAGE)

    # Registered system prompt, single registered user turn, no injected context.
    attachments = [r.get("attachment") or {} for r in native if r.get("type") == "attachment"]
    types = sorted({str(a.get("type")) for a in attachments})
    for category, pattern in REJECTED_ATTACHMENTS.items():
        hits = [kind for kind in types if pattern.search(kind)]
        if hits:
            violations.append(f"{category}: {', '.join(hits)}")
    registered_types = set(policy["audit"]["attachment_types_allowed"])
    for kind in types:
        if kind not in registered_types:
            violations.append("unregistered attachment type: " + kind)
    # Injected account context: keys are recorded, values never leave the transcript.
    found_keys: set[str] = set()
    for attachment in attachments:
        if attachment.get("type") == "session_context":
            context = attachment.get("context")
            # A context that is not a mapping cannot be inspected and is rejected.
            found_keys |= {str(k) for k in context} if isinstance(context, dict) else {"?"}
    context_keys = sorted(found_keys)
    unregistered = [k for k in context_keys
                    if k not in policy["audit"]["session_context_keys_allowed"]]
    if unregistered:
        violations.append("unregistered_session_context_key: " + ", ".join(unregistered))
    snapshots = [a for a in attachments if a.get("type") == "prompt_snapshot"]
    if not snapshots:
        errors.append(NO_SNAPSHOT)
    elif any(
        not isinstance(s.get("systemPrompt"), list) or "".join(s["systemPrompt"]) != system
        for s in snapshots
    ):
        violations.append("system prompt snapshot differs from the registered system prompt")
    if any(
        "tools" in s and sorted(t.get("name") for t in s["tools"]) != sorted(allowed)
        for s in snapshots
    ):
        violations.append("prompt snapshot tool list differs from the registered tool set")
    # The identity line sent ahead of the system prompt, and the schema as sent (#1341).
    prefixes = sorted({str(s["cliPrefix"]) for s in snapshots if "cliPrefix" in s})
    if any(prefix != policy["audit"]["cli_prefix"] for prefix in prefixes):
        violations.append("CLI prefix differs from the registered one")
    elif snapshots and not prefixes:
        errors.append(NO_PREFIX)
    if schema is not None:
        sent = [((t.get("schema") or {}).get("input_schema"))
                for s in snapshots for t in s.get("tools") or []
                if isinstance(t, dict) and t.get("name") == "StructuredOutput"]
        if any(value != schema for value in sent):
            violations.append("StructuredOutput schema as sent differs from the session's")
        elif snapshots and not sent:
            errors.append(NO_SENT_SCHEMA)
    # CLI-injected meta messages are classified, never counted as task turns (#1340).
    feedback: list[str] = []
    meta = [r for r in native if r.get("type") == "user" and r.get("isMeta") is True
            and not _tool_results(r)]
    for record in meta:
        said = _text((record.get("message") or {}).get("content")) or ""
        recovery: str | None = next((label for opening, label in META_OUTPUT_RECOVERY.items()
                                     if said.startswith(opening)), None)
        if said == ENFORCEMENT_NUDGE:
            feedback.append("CLI [structured-output-enforce] nudge")
        elif recovery is not None:
            feedback.append("CLI output-recovery message: " + recovery)
        elif said.startswith(META_SAFETY_STOP):
            refusals.append("CLI safety classifier stop message")
        elif said.startswith(META_STREAM_RECOVERY):
            violations.append("CLI stream-recovery continuation (runtime fallback)")
        else:
            violations.append("unregistered CLI meta message")
    turns = [r for r in native if r.get("type") == "user" and not _tool_results(r)
             and not any(r is m for m in meta)]
    if not turns:
        errors.append(NO_USER_TURN)
    elif len(turns) != 1 or _text((turns[0].get("message") or {}).get("content")) != prompt:
        violations.append("native user turn differs from the single registered prompt")
    # Nothing may ride along with a tool result (an injected reminder or context, #1341).
    if any(_tool_results(r) and len(_tool_results(r)) != len(_blocks(r))
           for r in native if r.get("type") == "user"):
        violations.append("tool result record carries other content")

    # Unique request/message identities (no silent resampling).
    pairs = {(r.get("requestId"), (r.get("message") or {}).get("id")) for r in native_assistants}
    blocks = [(r.get("requestId"), r.get("apiBlockIndex")) for r in native_assistants]
    requests = [request for request, _ in pairs]
    messages = [message for _, message in pairs]
    if (
        None in requests
        or None in messages
        or len(set(requests)) != len(requests)
        or len(set(messages)) != len(messages)
        or len(set(blocks)) != len(blocks)
    ):
        errors.append("request/message ids are missing, repeated or ambiguous")

    # Tool calls, results and receipts.
    uses = [
        b
        for e in stream_assistants
        if e.get("parent_tool_use_id") is None
        for b in _blocks(e)
        if b.get("type") == "tool_use"
    ]
    result_blocks: dict[str, list[dict[str, Any]]] = {}
    for event in stream:
        if event.get("type") == "user":
            for block in _tool_results(event):
                result_blocks.setdefault(str(block.get("tool_use_id")), []).append(block)
    native_uses = sorted(
        str(b.get("id")) for r in native_assistants for b in _blocks(r)
        if b.get("type") == "tool_use"
    )
    if sorted(str(b.get("id")) for b in uses) != native_uses or len(set(native_uses)) != len(
        native_uses
    ):
        errors.append("stream and native tool calls differ")
    observed: Counter[tuple[str, str, str]] = Counter()
    structured = []
    for use in uses:
        name = str(use.get("name"))
        if name not in allowed:
            violations.append("unregistered tool use: " + name)
            continue
        if name == "StructuredOutput":
            structured.append(use.get("input"))
            continue
        matched = result_blocks.get(str(use.get("id")), [])
        text = _text(matched[0].get("content")) if len(matched) == 1 else None
        try:
            if text is None:
                raise ValueError("missing")
            value = json.loads(text)
        except ValueError:
            errors.append("evidence call lacks exactly one bounded server result: " + name)
            continue
        observed[(name.removeprefix(EVIDENCE_PREFIX), value_hash(use.get("input")),
                  value_hash(value))] += 1
    expected = Counter(
        (r.get("tool"), r.get("input_sha256"), r.get("output_sha256")) for r in receipts
    )
    if observed != expected:
        errors.append("evidence tool calls and server receipts differ")
    if answer is not None:
        if not structured or structured[-1] != answer or result.get("structured_output") != answer:
            errors.append("StructuredOutput, final result and deposited answer differ")
    # The registered schema retry is a fresh session without feedback, so a session in
    # which the model was told about its output in-session can never be VALID.
    if len(structured) > 1:
        feedback.append("more than one StructuredOutput call")
    if any(block.get("is_error") for use in uses if use.get("name") == "StructuredOutput"
           for block in result_blocks.get(str(use.get("id")), [])):
        feedback.append("StructuredOutput validator error returned to the model")

    usage = result.get("usage") or {}
    violations = list(dict.fromkeys(violations))
    errors = list(dict.fromkeys(errors + violations))
    return {
        "errors": errors,
        "violations": violations,
        "refusals": list(dict.fromkeys(refusals)),
        "session_id": init.get("session_id"),
        "model": init.get("model"),
        "request_ids": sorted(r for r in requests if r is not None),
        "usage": {k: v for k, v in usage.items() if isinstance(v, int)},
        "model_usage": model_usage,
        # Coordinator scope, failed calls included (as in the Codex records); the shared
        # budget across children is recorded separately as shared_evidence_calls.
        "evidence_calls": sum(1 for b in uses if str(b.get("name")).startswith(EVIDENCE_PREFIX)),
        "structured_output_calls": len(structured),
        "structured_output_feedback": list(dict.fromkeys(feedback)),
        "runtime_diagnostics": {
            "api_retries": sum(1 for e in stream if e.get("type") == "system"
                               and e.get("subtype") == "api_retry"),
            "cli_prefix": prefixes[0] if len(prefixes) == 1 else prefixes or None,
            "attachment_types": types,
            "session_context_keys": context_keys,
            "init_agents": sorted(str(a) for a in init.get("agents") or []),
            "auxiliary_models": extra,
            "num_turns": result.get("num_turns"),
            "total_cost_usd": result.get("total_cost_usd"),
        },
    }


def session_status(audit: Mapping[str, Any]) -> str | None:
    """REFUSAL first (terminal, reported separately), then INVALID_TRACE; None if clean."""
    if audit["refusals"]:
        return "REFUSAL"
    if audit["errors"]:
        return "INVALID_TRACE"
    return None


def budget_errors(shared_calls: int, max_calls: int) -> list[str]:
    """Reject a session whose shared evidence budget file exceeds the registered limit."""
    return ["shared evidence budget exceeded"] if shared_calls > max_calls else []
