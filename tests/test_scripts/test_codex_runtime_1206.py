"""#1206: Codex evaluation-context inspection and clean-context audit support."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "prereg"))
import codex_runtime  # noqa: E402


def _sample_stream(thread_id: str, answer: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"type": "thread.started", "thread_id": thread_id},
        {"type": "turn.started"},
        {
            "type": "item.completed",
            "item": {
                "type": "agent_message",
                "text": json.dumps(answer),
            },
        },
        {
            "type": "turn.completed",
            "usage": {"input_tokens": 100, "output_tokens": 25},
        },
    ]


def _sample_native(
    thread_id: str,
    prompt: str,
    answer: dict[str, Any],
    *,
    inject_host_context: bool = False,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = [
        {
            "type": "session_meta",
            "payload": {
                "id": thread_id,
                "cli_version": "0.154.0",
                "model_provider": "openai",
                "source": "exec",
            },
        },
        {
            "type": "turn_context",
            "payload": {
                "model": "gpt-6-astra",
                "effort": "high",
                "approval_policy": "never",
                "sandbox_policy": {"type": "read-only"},
            },
        },
    ]
    if inject_host_context:
        records.extend(
            [
                {
                    "type": "response_item",
                    "payload": {
                        "type": "message",
                        "role": "developer",
                        "content": [
                            {
                                "type": "input_text",
                                "text": "<skills_instructions>\n## Skills\n- demo\n</skills_instructions>",
                            }
                        ],
                        "internal_chat_message_metadata_passthrough": {
                            "content_item_kinds": [
                                "host_skills.instructions",
                                "permissions.instructions",
                            ]
                        },
                    },
                },
                {
                    "type": "response_item",
                    "payload": {
                        "type": "message",
                        "role": "user",
                        "content": [
                            {
                                "type": "input_text",
                                "text": "# AGENTS.md instructions\n\n<INSTRUCTIONS>\nglobal rule\n</INSTRUCTIONS>",
                            },
                            {
                                "type": "input_text",
                                "text": "<environment_context>\n  <cwd>/tmp/cwd</cwd>\n</environment_context>",
                            },
                        ],
                        "internal_chat_message_metadata_passthrough": {
                            "content_item_kinds": [
                                "agents_md.instructions",
                                "environments.environment_context",
                            ]
                        },
                    },
                },
                {
                    "type": "world_state",
                    "payload": {
                        "state": {
                            "agents_md": {"text": "global rule\n"},
                            "host_skills": {
                                "body": "<skills_instructions>\n## Skills\n- demo\n</skills_instructions>"
                            },
                        }
                    },
                },
            ]
        )
    else:
        records.append(
            {
                "type": "response_item",
                "payload": {
                    "type": "message",
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": "<environment_context>\n  <cwd>/tmp/cwd</cwd>\n</environment_context>",
                        }
                    ],
                    "internal_chat_message_metadata_passthrough": {
                        "content_item_kinds": ["environments.environment_context"]
                    },
                },
            }
        )
    records.extend(
        [
            {
                "type": "response_item",
                "payload": {
                    "type": "message",
                    "role": "user",
                    "content": [{"type": "input_text", "text": prompt}],
                },
            },
            {
                "type": "response_item",
                "payload": {
                    "type": "message",
                    "role": "assistant",
                    "phase": "final_answer",
                    "content": [{"type": "output_text", "text": json.dumps(answer)}],
                },
            },
            {
                "type": "token_usage_record",
                "payload": {
                    "thread_id": thread_id,
                    "response_id": "resp_1",
                    "usage": {"input_tokens": 100, "output_tokens": 25},
                },
            },
            {
                "type": "event_msg",
                "payload": {"type": "task_complete"},
            },
        ]
    )
    return records


def test_inspect_injected_context_detects_codex_host_envelope() -> None:
    prompt = "Registered L0 task prompt."
    answer = {"ok": True}
    injected = _sample_native("t-1", prompt, answer, inject_host_context=True)
    report = codex_runtime.inspect_injected_context(injected, expected_prompt=prompt)
    assert report["agents_md_injected"] is True
    assert report["agents_md_item_bytes"] > 0
    assert report["agents_md_world_bytes"] == len(b"global rule\n")
    assert isinstance(report["agents_md_sha256"], str)
    assert report["host_skills_injected"] is True
    assert report["host_skills_item_bytes"] > 0
    assert report["user_task_message_count"] == 1
    assert report["prompt_matches_expected"] is True

    clean = _sample_native("t-2", prompt, answer, inject_host_context=False)
    clean_report = codex_runtime.inspect_injected_context(clean, expected_prompt=prompt)
    assert clean_report["agents_md_injected"] is False
    assert clean_report["agents_md_item_bytes"] == 0
    assert clean_report["agents_md_world_bytes"] == 0
    assert clean_report["agents_md_sha256"] is None
    assert clean_report["host_skills_injected"] is False
    assert clean_report["host_skills_item_bytes"] == 0
    assert clean_report["user_task_message_count"] == 1
    assert clean_report["prompt_matches_expected"] is True


def test_audit_session_preserves_default_behavior_and_supports_clean_context_gate() -> None:
    thread_id = "thread-1206"
    prompt = "Registered L0 task prompt."
    answer: dict[str, Any] = {"recommendations": []}
    stream = _sample_stream(thread_id, answer)
    injected_native = _sample_native(thread_id, prompt, answer, inject_host_context=True)

    # Default mode preserves backward compatibility for existing sealed cohorts.
    default_audit = codex_runtime.audit_session(
        stream,
        injected_native,
        [],
        model="gpt-6-astra",
        cli_version="0.154.0",
        arm="L0",
        allowed_tools=set(),
        answer=answer,
    )
    assert default_audit["errors"] == []
    assert "context_audit" not in default_audit

    # Opt-in strict mode flags injected AGENTS.md and host skills, and checks prompt fidelity.
    strict_audit = codex_runtime.audit_session(
        stream,
        injected_native,
        [],
        model="gpt-6-astra",
        cli_version="0.154.0",
        arm="L0",
        allowed_tools=set(),
        answer=answer,
        enforce_clean_context=True,
        expected_prompt="Different prompt",
    )
    assert "unregistered AGENTS.md instructions injected into native session" in strict_audit["errors"]
    assert "unregistered host skills instructions injected into native session" in strict_audit["errors"]
    assert "native user task prompt differs from registered input.txt" in strict_audit["errors"]
    assert strict_audit["context_audit"]["agents_md_injected"] is True

    # Clean native record passes strict mode when prompt matches.
    clean_native = _sample_native(thread_id, prompt, answer, inject_host_context=False)
    clean_audit = codex_runtime.audit_session(
        stream,
        clean_native,
        [],
        model="gpt-6-astra",
        cli_version="0.154.0",
        arm="L0",
        allowed_tools=set(),
        answer=answer,
        enforce_clean_context=True,
        expected_prompt=prompt,
    )
    assert clean_audit["errors"] == []
    assert clean_audit["context_audit"]["agents_md_injected"] is False
    assert clean_audit["context_audit"]["host_skills_injected"] is False
    assert clean_audit["context_audit"]["prompt_matches_expected"] is True


def test_retain_native_uses_codex_home_when_provided(tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    thread_id = "abc-123"
    (work / "stream.jsonl").write_text(
        json.dumps({"type": "thread.started", "thread_id": thread_id}) + "\n",
        encoding="utf-8",
    )
    codex_home = tmp_path / "isolated_codex_home"
    rollout_dir = codex_home / "sessions" / "2026" / "10" / "15"
    rollout_dir.mkdir(parents=True)
    rollout = rollout_dir / f"rollout-2026-10-15T00-00-00-{thread_id}.jsonl"
    rollout.write_text(json.dumps({"type": "session_meta"}) + "\n", encoding="utf-8")

    copied = codex_runtime.retain_native(work, codex_home=codex_home)
    assert copied == work / "native.jsonl"
    assert copied.read_text(encoding="utf-8") == rollout.read_text(encoding="utf-8")
