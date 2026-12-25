"""Keep built-in discovery separate from evidence receipts (#855)."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from codex_runtime import audit_session, make_command  # noqa: E402
from tests.test_codex_program_runtime import trace  # noqa: E402


def discovery_trace():
    """Wire shape observed in the rejected Sol L2 canary, with invented evidence."""
    stream, native, receipts = trace()
    for index, (name, key) in enumerate(
        [("list_mcp_resources", "resources"), ("list_mcp_resource_templates", "resourceTemplates")]
    ):
        item = {
            "id": f"discovery-{index}",
            "type": "mcp_tool_call",
            "server": "codex",
            "tool": name,
            "arguments": {},
        }
        stream[1:1] = [
            {"type": "item.started", "item": {**item, "status": "in_progress"}},
            {
                "type": "item.completed",
                "item": {
                    **item,
                    "status": "completed",
                    "error": None,
                    "result": {"content": [{"type": "text", "text": json.dumps({key: []})}]},
                },
            },
        ]
    return stream, native, receipts


def audit(parts, enabled=True, arm="L2"):
    return audit_session(
        *parts,
        model="test-model",
        cli_version="0.154.0",
        arm=arm,
        allowed_tools={"echo"},
        answer={"ok": True},
        allow_empty_discovery=enabled,
    )


def test_prospectively_registered_empty_discovery_does_not_masquerade_as_evidence():
    result = audit(discovery_trace())
    assert result["errors"] == []
    assert result["evidence_calls"] == 1
    assert result["discovery_calls"] == 2


@pytest.mark.parametrize(
    "change",
    [
        "nonempty",
        "server",
        "arguments",
        "missing_start",
        "duplicate",
        "failed",
        "old_policy",
        "no_tools",
    ],
)
def test_discovery_exception_cannot_admit_other_payloads_or_old_trials(change):
    parts = copy.deepcopy(discovery_trace())
    stream, _, _ = parts
    if change == "nonempty":
        stream[2]["item"]["result"]["content"][0]["text"] = (
            '{"resourceTemplates":[{"uri":"private://unexpected"}]}'
        )
    elif change == "server":
        for event in stream[1:3]:
            event["item"]["server"] = "other-server"
    elif change == "arguments":
        for event in stream[1:3]:
            event["item"]["arguments"] = {"server": "other-server"}
    elif change == "missing_start":
        stream.pop(1)
    elif change == "duplicate":
        stream.insert(3, copy.deepcopy(stream[2]))
    elif change == "failed":
        stream[2]["item"]["error"] = {"message": "failed"}
    assert audit(parts, enabled=change != "old_policy", arm="L1" if change == "no_tools" else "L2")[
        "errors"
    ]


def test_local_catalog_controls_are_explicit_and_do_not_modify_global_settings(tmp_path):
    catalog = tmp_path / "model_catalog.json"
    command = make_command(
        tmp_path,
        model="test-model",
        arm="L2",
        server=["python", "server.py"],
        tools=["echo"],
        catalog=catalog,
    )
    settings = [command[index + 1] for index, token in enumerate(command[:-1]) if token == "-c"]
    assert "model_catalog_json=" + json.dumps(str(catalog)) in settings
    assert "tools.update_plan.enabled=false" in settings
    assert "tools.experimental_request_user_input.enabled=false" in settings
    for feature in (
        "token_budget",
        "current_time_reminder",
        "deferred_executor",
        "request_permissions_tool",
    ):
        assert command[command.index(feature) - 1] == "--disable"
    assert "--ignore-user-config" in command and "--ignore-rules" in command


@pytest.mark.parametrize("change", [None, "drift", "patch", "extra_model", "clock"])
def test_model_catalog_is_pinned_and_removes_unregistered_tool_capabilities(tmp_path, change):
    import hashlib
    from codex_tool_policy import validate_catalog

    path = tmp_path / "model_catalog.json"
    rows = [
        {
            "slug": name,
            "apply_patch_tool_type": None,
            "shell_type": "disabled",
            "experimental_supported_tools": [],
        }
        for name in ("gpt-6-astra", "gpt-5.6-sol")
    ]
    if change == "patch":
        rows[0]["apply_patch_tool_type"] = "freeform"
    elif change == "clock":
        rows[0]["experimental_supported_tools"] = ["clock"]
    elif change == "extra_model":
        rows.append({**rows[0], "slug": "unregistered"})
    path.write_text(json.dumps({"models": rows}))
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    if change == "drift":
        path.write_text(path.read_text() + "\n")
    if change is None:
        validate_catalog(path, sha, "gpt-6-astra")
    else:
        with pytest.raises(ValueError, match="catalog"):
            validate_catalog(path, sha, "gpt-6-astra")
