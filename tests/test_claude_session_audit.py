"""Session audit for the registered Claude cohorts, on invented transcripts only.

A Claude session certifies only when its native transcript and stream show the
registered model at effort high, the arm's exact tool set, the registered system
prompt and user turn, no fallback, no injected memory/hook/skill/budget/tool-search
context, receipts that join every evidence call, and an answer equal to the final
StructuredOutput. Refusals are a separate terminal status, never a trace failure.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from claude_fake_cli import MUTATIONS, PROPOSAL, valid_session  # noqa: E402
from claude_session_audit import (  # noqa: E402
    REJECTED_ATTACHMENTS,
    audit_session,
    budget_errors,
    session_status,
)
from evidence_server import TOOLS  # noqa: E402

POLICY = json.loads((ROOT / "provenance/prereg/claude_runtime_policy_v1.json").read_text())
SID = "11111111-2222-4333-8444-555555555555"
MODEL = "claude-fable-5-1"
SYSTEM = "registered system prompt\n"
PROMPT = "registered task\n"
EVIDENCE = [f"mcp__evidence__{name}" for name, _, _ in TOOLS]
CALL: tuple[str, dict[str, Any], str] = (
    "mcp__evidence__list_evidence", {}, json.dumps({"files": ["invented.csv"]})
)


def value_hash(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def session(role: str = "L2", calls=(CALL,)):
    tools = POLICY["allowed_tools"][role]
    stream, native = valid_session(session_id=SID, model=MODEL, role=role, tools=tools,
                                   system=SYSTEM, prompt=PROMPT, answer=PROPOSAL,
                                   calls=list(calls))
    receipts = [
        {"timestamp": "2026-10-06T00:00:00+00:00", "rpc_id": i + 2,
         "tool": name.removeprefix("mcp__evidence__"), "failed": False,
         "input_sha256": value_hash(args), "output_sha256": value_hash(json.loads(text))}
        for i, (name, args, text) in enumerate(calls)
    ]
    return stream, native, receipts


def audit(stream, native, receipts, role: str = "L2", answer=PROPOSAL, policy=POLICY):
    return audit_session(
        stream, native, receipts, session_id=SID, model=MODEL, effort="high",
        cli_version="2.1.292", role=role, system=SYSTEM, prompt=PROMPT, answer=answer,
        policy=policy,
    )


@pytest.mark.parametrize("role, calls", [("L0", ()), ("L1", ()), ("L2", (CALL,)),
                                         ("L3_child", (CALL,))])
def test_registered_session_certifies(role, calls):
    result = audit(*session(role, calls), role=role)
    assert result["errors"] == [] and result["refusals"] == []
    assert session_status(result) is None
    assert result["session_id"] == SID and result["model"] == MODEL
    assert result["evidence_calls"] == len(calls)
    assert result["structured_output_calls"] == 1
    assert "prompt_snapshot" in result["runtime_diagnostics"]["attachment_types"]


@pytest.mark.parametrize(
    "mutation, status, message",
    [
        ("wrong_model", "INVALID_TRACE", "model"),
        ("wrong_effort", "INVALID_TRACE", "effort"),
        ("fallback_event", "INVALID_TRACE", "fallback"),
        ("fallback_block", "INVALID_TRACE", "fallback"),
        ("extra_tool", "INVALID_TRACE", "tool"),
        ("agent_tool_use", "INVALID_TRACE", "tool"),
        ("claude_md_attachment", "INVALID_TRACE", "memory_or_claude_md_attachment"),
        ("budget_attachment", "INVALID_TRACE", "budget_attachment"),
        ("system_mismatch", "INVALID_TRACE", "system prompt"),
        ("auxiliary_model_usage", "INVALID_TRACE", "modelUsage"),
        ("receipt_mismatch", "INVALID_TRACE", "receipt"),
        ("duplicate_request_id", "INVALID_TRACE", "request"),
        ("injected_user_turn", "INVALID_TRACE", "user turn"),
        ("answer_mismatch", "INVALID_TRACE", "answer"),
        ("foreign_session", "INVALID_TRACE", "session"),
        ("refusal", "REFUSAL", "refusal"),
        ("refusal_stop_reason", "REFUSAL", "refusal"),
        ("refusal_fallback", "REFUSAL", "refusal"),
        ("safety_stop", "REFUSAL", "safety"),
    ],
)
def test_each_registered_rejection(mutation, status, message):
    stream, native, receipts = session()
    MUTATIONS[mutation](stream, native)
    result = audit(stream, native, receipts)
    assert session_status(result) == status
    found = result["refusals"] if status == "REFUSAL" else result["errors"]
    assert any(message in text for text in found), found


def test_refusal_takes_precedence_over_trace_errors():
    stream, native, receipts = session()
    MUTATIONS["refusal_fallback"](stream, native)
    MUTATIONS["wrong_model"](stream, native)
    result = audit(stream, native, receipts)
    assert result["errors"] and session_status(result) == "REFUSAL"


def test_auxiliary_title_model_is_one_policy_switch():
    stream, native, receipts = session()
    MUTATIONS["auxiliary_model_usage"](stream, native)
    assert session_status(audit(stream, native, receipts)) == "INVALID_TRACE"
    allowing = copy.deepcopy(POLICY)
    allowing["audit"]["auxiliary_models_allowed"] = ["claude-haiku-4-5-20251001"]
    result = audit(stream, native, receipts, policy=allowing)
    assert result["errors"] == []
    assert result["runtime_diagnostics"]["auxiliary_models"] == ["claude-haiku-4-5-20251001"]


@pytest.mark.parametrize("change", ["missing", "extra", "output", "input", "tool"])
def test_receipts_must_join_every_evidence_call(change):
    stream, native, receipts = session()
    if change == "missing":
        receipts = []
    elif change == "extra":
        receipts = receipts + [{**receipts[0], "rpc_id": 99}]
    elif change == "output":
        receipts[0]["output_sha256"] = "0" * 64
    elif change == "input":
        receipts[0]["input_sha256"] = "0" * 64
    else:
        receipts[0]["tool"] = "read_evidence"
    result = audit(stream, native, receipts)
    assert any("receipt" in error for error in result["errors"])


def test_error_results_join_their_failed_receipts():
    error = json.dumps({"status": "ERROR", "reason": "shared evidence tool-call budget exhausted"})
    stream, native, receipts = session(calls=(("mcp__evidence__read_evidence",
                                               {"file": "x"}, error),))
    for event in stream:
        if event.get("type") == "user":
            block = event["message"]["content"][0]
            if block["content"][0]["text"] == error:
                block["content"], block["is_error"] = error, True
    receipts[0]["failed"] = True
    assert audit(stream, native, receipts)["errors"] == []


def test_no_tool_arm_rejects_an_evidence_call_even_if_joined():
    stream, native, receipts = session("L2")
    for event in stream:
        if event.get("type") == "system":
            event["tools"], event["mcp_servers"] = ["StructuredOutput"], []
    for record in native:
        if record.get("attachment", {}).get("type") == "prompt_snapshot":
            record["attachment"]["tools"] = [{"name": "StructuredOutput"}]
    result = audit(stream, native, receipts, role="L1")
    assert any("unregistered tool" in error for error in result["errors"])


def test_tool_arm_requires_a_connected_evidence_server():
    stream, native, receipts = session()
    stream[0]["mcp_servers"] = [{"name": "evidence", "status": "failed"}]
    assert any("evidence server" in e for e in audit(stream, native, receipts)["errors"])


def test_api_key_billing_is_not_the_registered_login():
    stream, native, receipts = session()
    stream[0]["apiKeySource"] = "ANTHROPIC_API_KEY"
    assert any("subscription" in e for e in audit(stream, native, receipts)["errors"])


def test_missing_answer_still_audits_the_trace_for_a_schema_retry():
    stream, native, receipts = session()
    assert audit(stream, native, receipts, answer=None)["errors"] == []
    MUTATIONS["wrong_effort"](stream, native)
    assert audit(stream, native, receipts, answer=None)["errors"]


def test_attachment_types_are_recorded_and_rejection_classes_are_registered():
    stream, native, receipts = session()
    types = audit(stream, native, receipts)["runtime_diagnostics"]["attachment_types"]
    assert types == sorted(types) and "environment" in types
    assert set(REJECTED_ATTACHMENTS) <= set(POLICY["audit"]["reject"])


@pytest.mark.parametrize("kind", ["skill_listing", "hook_success", "deferred_tools_delta",
                                  "relevant_memories", "dynamic_skill"])
def test_other_injected_context_classes_are_rejected(kind):
    stream, native, receipts = session()
    native.insert(1, {"type": "attachment", "sessionId": SID, "attachment": {"type": kind}})
    assert session_status(audit(stream, native, receipts)) == "INVALID_TRACE"


@pytest.mark.parametrize("calls, limit, errors", [(24, 24, 0), (25, 24, 1), (0, 24, 0)])
def test_shared_evidence_budget(calls, limit, errors):
    assert len(budget_errors(calls, limit)) == errors


# ---------------------------------------------------------------------------
# In-session structured-output feedback (registered: the retry has no feedback).
# ---------------------------------------------------------------------------

REJECTED = ("StructuredOutput", {"factors": "not-an-array"},
            "Output does not match required schema: root: invented", True)


def test_a_validator_rejection_seen_by_the_model_is_structured_output_feedback():
    stream, native, receipts = session("L1", calls=())
    stream2, native2 = valid_session(session_id=SID, model=MODEL, role="L1",
                                     tools=POLICY["allowed_tools"]["L1"], system=SYSTEM,
                                     prompt=PROMPT, answer=PROPOSAL, calls=[REJECTED])
    clean = audit(stream, native, receipts, role="L1")
    assert clean["structured_output_feedback"] == [] and clean["structured_output_calls"] == 1
    result = audit(stream2, native2, [], role="L1")
    assert result["errors"] == [] and result["refusals"] == []
    assert result["structured_output_calls"] == 2
    assert any("validator" in f for f in result["structured_output_feedback"])
    assert any("more than one" in f for f in result["structured_output_feedback"])


def test_the_cli_enforcement_nudge_is_feedback_not_an_injected_task_turn():
    stream, native, receipts = session("L1", calls=())
    MUTATIONS["enforcement_nudge"](stream, native)
    result = audit(stream, native, receipts, role="L1")
    assert result["errors"] == []
    assert any("structured-output-enforce" in f for f in result["structured_output_feedback"])
    # Any other extra user turn is still an injected turn.
    MUTATIONS["injected_user_turn"](stream, native)
    assert any("user turn" in e for e in audit(stream, native, receipts, role="L1")["errors"])


# ---------------------------------------------------------------------------
# Injected session context: keys recorded (never values), unregistered keys rejected.
# ---------------------------------------------------------------------------

def test_session_context_keys_are_recorded_without_their_values():
    from claude_fake_cli import SESSION_CONTEXT_VALUE

    result = audit(*session())
    assert result["errors"] == []
    assert result["runtime_diagnostics"]["session_context_keys"] == ["userEmail"]
    assert SESSION_CONTEXT_VALUE not in json.dumps(result)


def test_an_unregistered_session_context_key_is_rejected():
    stream, native, receipts = session()
    MUTATIONS["session_context_key"](stream, native)
    result = audit(stream, native, receipts)
    assert session_status(result) == "INVALID_TRACE"
    assert any("session_context" in e and "attachedProject" in e for e in result["errors"])
    assert POLICY["audit"]["session_context_keys_allowed"] == ["userEmail"]


# ---------------------------------------------------------------------------
# Every registered rule fails when removed (review mutation findings).
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "mutation, role, status, message",
    [
        ("fallback_message", "L2", "INVALID_TRACE", "fallback_message"),
        ("result_refusal", "L2", "REFUSAL", "final result refusal"),
        ("stop_details_refusal", "L2", "REFUSAL", "refusal stop_reason"),
        ("permission_mode", "L2", "INVALID_TRACE", "permission mode"),
        ("init_version", "L2", "INVALID_TRACE", "version"),
        ("native_version", "L2", "INVALID_TRACE", "version"),
        ("init_skills", "L2", "INVALID_TRACE", "unregistered skills"),
        ("init_slash_commands", "L2", "INVALID_TRACE", "unregistered slash_commands"),
        ("init_plugins", "L2", "INVALID_TRACE", "unregistered plugins"),
        ("mcp_server", "L0", "INVALID_TRACE", "L0/L1 must not load an MCP server"),
        ("mcp_server", "L1", "INVALID_TRACE", "L0/L1 must not load an MCP server"),
        ("per_turn_effort", "L2", "INVALID_TRACE", "effort"),
        ("repeated_api_block", "L2", "INVALID_TRACE", "request/message ids"),
        ("native_tool_id", "L2", "INVALID_TRACE", "stream and native tool calls differ"),
        ("snapshot_tools", "L2", "INVALID_TRACE", "prompt snapshot tool list"),
        ("duplicate_result", "L2", "INVALID_TRACE", "exactly one init and one result"),
        ("no_native_assistant", "L2", "INVALID_TRACE", "no assistant record"),
    ],
)
def test_each_further_registered_rejection(mutation, role, status, message):
    calls = (CALL,) if role == "L2" else ()
    stream, native, receipts = session(role, calls)
    MUTATIONS[mutation](stream, native)
    result = audit(stream, native, receipts, role=role)
    assert session_status(result) == status
    found = result["refusals"] if status == "REFUSAL" else result["errors"]
    assert any(message in text for text in found), found


def test_a_message_split_into_per_block_records_is_accepted():
    stream, native, receipts = session()
    MUTATIONS["split_api_block"](stream, native)
    assert audit(stream, native, receipts)["errors"] == []


# ---------------------------------------------------------------------------
# Pre-tag review (#1337, #1338, #1340, #1341): fallbacks the pinned binary records on
# the message usage, injected context through attachment types the deny-list missed,
# CLI-injected meta messages, and transcript lines split on Unicode separators.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mutation, message", [
    ("fallback_message", "fallback_message usage iteration"),
    ("fallback_message_result", "fallback_message usage iteration"),
    ("fallback_credit", "fallback_credit"),
    ("abandoned_stream_partial", "stream and native assistant messages differ"),
    ("aborted_mid_stream", "aborted mid-stream"),
])
def test_runtime_and_server_fallback_markers_are_rejected(mutation, message):
    stream, native, receipts = session()
    MUTATIONS[mutation](stream, native)
    result = audit(stream, native, receipts)
    assert session_status(result) == "INVALID_TRACE"
    assert any(message in e for e in result["errors"]), result["errors"]
    assert any(message in v for v in result["violations"]), result["violations"]


def test_api_retries_are_counted_but_not_rejected():
    stream, native, receipts = session()
    MUTATIONS["api_retry"](stream, native)
    result = audit(stream, native, receipts)
    assert result["errors"] == []
    assert result["runtime_diagnostics"]["api_retries"] == 1


@pytest.mark.parametrize("kind", __import__("claude_fake_cli").INJECTED_ATTACHMENTS)
def test_every_unregistered_attachment_type_is_rejected(kind):
    stream, native, receipts = session()
    MUTATIONS["attachment_" + kind](stream, native)
    result = audit(stream, native, receipts)
    assert session_status(result) == "INVALID_TRACE"
    assert any("unregistered attachment type: " + kind in e for e in result["errors"])


def test_the_registered_attachment_allowlist_covers_a_clean_session():
    allowed = POLICY["audit"]["attachment_types_allowed"]
    for role, calls in [("L0", ()), ("L2", (CALL,))]:
        result = audit(*session(role, calls), role=role)
        assert result["errors"] == []
        assert set(result["runtime_diagnostics"]["attachment_types"]) <= set(allowed)
    assert "context_sections" not in allowed


@pytest.mark.parametrize("kind", ["no_valid_tool_call", "malformed_tool_call",
                                  "no_visible_output", "output_token_limit"])
def test_cli_output_recovery_messages_are_feedback_not_task_turns(kind):
    stream, native, receipts = session()
    MUTATIONS["meta_" + kind](stream, native)
    result = audit(stream, native, receipts)
    assert result["errors"] == [] and result["refusals"] == []
    assert any("CLI output-recovery message" in f for f in result["structured_output_feedback"])


def test_a_cli_safety_classifier_stop_message_is_refusal_evidence():
    stream, native, receipts = session()
    MUTATIONS["meta_safety_classifier"](stream, native)
    result = audit(stream, native, receipts)
    assert session_status(result) == "REFUSAL"
    assert any("safety classifier" in r for r in result["refusals"])


@pytest.mark.parametrize("kind, message", [
    ("stream_cut_off", "stream-recovery continuation"),
    ("permission_hook", "unregistered CLI meta message"),
    ("stop_hook", "unregistered CLI meta message"),
])
def test_other_cli_meta_messages_are_trace_violations(kind, message):
    stream, native, receipts = session()
    MUTATIONS["meta_" + kind](stream, native)
    result = audit(stream, native, receipts)
    assert session_status(result) == "INVALID_TRACE"
    assert any(message in e for e in result["errors"]), result["errors"]
    assert not any("user turn" in e for e in result["errors"])


def test_text_injected_beside_a_tool_result_is_rejected():
    stream, native, receipts = session()
    MUTATIONS["tool_result_extra_text"](stream, native)
    result = audit(stream, native, receipts)
    assert session_status(result) == "INVALID_TRACE"
    assert any("tool result record carries other content" in e for e in result["errors"])


def test_transcripts_split_only_on_line_feeds(tmp_path):
    from claude_runtime import read_jsonl

    path = tmp_path / "native.jsonl"
    texts = ["a b", "c d", "e\x85f", "g\x1ch", "i\x0bj", "k\x0cl"]
    path.write_text("".join(json.dumps({"text": t}, ensure_ascii=False) + "\n" for t in texts))
    assert [row["text"] for row in read_jsonl(path)] == texts



# ---------------------------------------------------------------------------
# Live synthetic probe of 2026-10-10 (claude-opus-5-5, L0): the attachments and prompt
# snapshot a real 2.1.292 session writes; the identity prefix and the schema as sent.
# ---------------------------------------------------------------------------

SCHEMA = {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"]}


def _with_schema(role: str = "L2", calls=(CALL,)):
    tools = POLICY["allowed_tools"][role]
    stream, native = valid_session(session_id=SID, model=MODEL, role=role, tools=tools,
                                   system=SYSTEM, prompt=PROMPT, answer=PROPOSAL,
                                   calls=list(calls), schema=SCHEMA)
    return stream, native, session(role, calls)[2]


def test_the_attachments_of_a_live_session_are_registered():
    result = audit(*session())
    assert result["errors"] == []
    seen = set(result["runtime_diagnostics"]["attachment_types"])
    assert {"model", "total_tokens_reminder", "credential_org"} <= seen
    assert seen <= set(POLICY["audit"]["attachment_types_allowed"])


def test_the_cli_prefix_and_the_sent_schema_are_the_registered_ones():
    stream, native, receipts = _with_schema()
    clean = audit_session(stream, native, receipts, session_id=SID, model=MODEL,
                          effort="high", cli_version="2.1.292", role="L2", system=SYSTEM,
                          prompt=PROMPT, answer=PROPOSAL, policy=POLICY, schema=SCHEMA)
    assert clean["errors"] == []
    assert clean["runtime_diagnostics"]["cli_prefix"] == POLICY["audit"]["cli_prefix"]
    for mutation, message in (("cli_prefix", "CLI prefix differs"),
                              ("sent_schema", "StructuredOutput schema as sent differs")):
        stream, native, receipts = _with_schema()
        MUTATIONS[mutation](stream, native)
        result = audit_session(stream, native, receipts, session_id=SID, model=MODEL,
                               effort="high", cli_version="2.1.292", role="L2",
                               system=SYSTEM, prompt=PROMPT, answer=PROPOSAL, policy=POLICY,
                               schema=SCHEMA)
        assert session_status(result) == "INVALID_TRACE"
        assert any(message in v for v in result["violations"]), result["violations"]


def test_the_registered_cli_prefix_is_the_live_one():
    from claude_fake_cli import CLI_PREFIX

    assert POLICY["audit"]["cli_prefix"] == CLI_PREFIX


@pytest.mark.parametrize("mutation", ["mcp_source", "mcp_pending"])
def test_the_evidence_server_is_the_dynamic_connected_one_the_live_cli_reports(mutation):
    assert POLICY["mcp"]["required_in_init"] == [
        {"name": "evidence", "source": "dynamic", "status": "connected"}]
    assert audit(*session())["errors"] == []
    stream, native, receipts = session()
    MUTATIONS[mutation](stream, native)
    result = audit(stream, native, receipts)
    assert session_status(result) == "INVALID_TRACE"
    assert any("evidence server" in v for v in result["violations"])


# ---------------------------------------------------------------------------
# Second review round (#K3): rules that failed open or fired on the wrong evidence.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mutation, message", [
    ("multi_block_record", "more than one content block"),
    ("result_fallback_credit", "fallback_credit"),
])
def test_a_non_streamed_record_and_a_result_fallback_credit_are_violations(mutation, message):
    stream, native, receipts = session()
    MUTATIONS[mutation](stream, native)
    result = audit(stream, native, receipts)
    assert session_status(result) == "INVALID_TRACE"
    assert any(message in v for v in result["violations"]), result["violations"]


def test_a_session_without_the_cli_prefix_cannot_certify():
    stream, native, receipts = session()
    MUTATIONS["no_cli_prefix"](stream, native)
    result = audit(stream, native, receipts)
    assert session_status(result) == "INVALID_TRACE"
    assert any("lacks the CLI prefix" in e for e in result["errors"])
    assert not any("lacks the CLI prefix" in v for v in result["violations"])


def test_the_sent_schema_must_be_present_when_the_schema_is_known():
    stream, native, receipts = _with_schema()
    for record in native:
        attachment = record.get("attachment") or {}
        if attachment.get("tools"):
            record["attachment"] = {**attachment, "tools": [
                t for t in attachment["tools"] if t.get("name") != "StructuredOutput"]}
    result = audit_session(stream, native, receipts, session_id=SID, model=MODEL,
                           effort="high", cli_version="2.1.292", role="L2", system=SYSTEM,
                           prompt=PROMPT, answer=PROPOSAL, policy=POLICY, schema=SCHEMA)
    assert any("lacks the StructuredOutput schema" in e for e in result["errors"])


def test_the_stream_only_rule_needs_a_native_transcript():
    stream, native, receipts = session()
    result = audit(stream, [], receipts)
    assert not any("stream-only" in v for v in result["violations"])


def test_a_refusal_in_a_truncated_transcript_is_still_found():
    from claude_session_audit import transcript_refusals

    stream, native, receipts = session()
    MUTATIONS["stop_details_refusal"](stream, native)
    assert transcript_refusals(native) == ["refusal stop_reason"]
    MUTATIONS["meta_safety_classifier"](stream, native)
    assert "CLI safety classifier stop message" in transcript_refusals(native)
