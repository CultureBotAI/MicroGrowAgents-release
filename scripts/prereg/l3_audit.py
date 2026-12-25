"""Certify completed specialist work from retained Claude Code runtime records."""

from __future__ import annotations

import re
from typing import Any

ROLES = {"evidence-specialist", "genome-specialist", "audit-specialist"}


def _rendered_completion(record: dict[str, Any]) -> tuple[str, str] | None:
    """Read a delivered native notification, excluding queue-only records."""
    attachment = record.get("attachment")
    rendered = record.get("rendered")
    if (
        record.get("type") != "attachment"
        or not isinstance(attachment, dict)
        or attachment.get("type") != "queued_command"
        or attachment.get("commandMode") != "task-notification"
        or not isinstance(rendered, list)
    ):
        return None
    prompt = attachment.get("prompt")
    if (
        not isinstance(prompt, str)
        or not prompt.strip().startswith("<task-notification>")
        or not prompt.strip().endswith("</task-notification>")
        or not any(
            isinstance(item, dict)
            and isinstance(item.get("content"), str)
            and item["content"].strip().startswith("<system-reminder>")
            and item["content"].strip().endswith("</system-reminder>")
            and prompt in item["content"]
            for item in rendered
        )
    ):
        return None
    tags = [
        re.findall(rf"<{name}>([^<]*)</{name}>", prompt)
        for name in ["task-id", "tool-use-id", "status"]
    ]
    if any(len(values) != 1 or not values[0].strip() for values in tags):
        return None
    task, tool, status = (values[0].strip() for values in tags)
    return (tool, task) if status == "completed" else None


def audit_l3_completion(
    records: list[dict[str, Any]],
    summary: dict[str, Any],
    calls: list[dict[str, Any]],
    result: dict[str, Any],
) -> list[str]:
    """Require three completed children and joined receipts before the final output.

    A requested scheduling flag is not a completion record. Claude Code may
    choose background execution even when that optional flag is absent.
    """
    errors = []
    stats = result.get("subagent_stats", {})
    if (
        any(
            stats.get(key) != value
            for key, value in {
                "spawned": 3,
                "completed": 3,
                "failed": 0,
                "max_depth": 1,
                "spawned_by_subagents": 0,
            }.items()
        )
        or stats.get("by_type") != dict.fromkeys(ROLES, 1)
        or stats.get("killed") != {"parent": 0, "user": 0, "system": 0}
        or stats.get("refused") != {"depth_limit": 0, "concurrency_limit": 0, "budget": 0}
    ):
        errors.append("runtime does not certify exactly three completed specialists")
    children = summary.get("child_transcripts", [])
    child_ids = {row.get("agent_id") for row in children}
    if len(children) != 3 or len(child_ids) != 3 or None in child_ids:
        errors.append("incomplete child-model trace coverage")
    for child in children:
        real = [
            call
            for call in calls
            if call.get("agent_id") == child.get("agent_id")
            and call.get("model")
            and call["model"] != "<synthetic>"
            and call.get("source_transcript_sha256") == child.get("sha256")
        ]
        if not real:
            errors.append("child lacks real model calls joined to its transcript")

    requests, launches, outputs = [], {}, []
    receipts: dict[Any, tuple[Any, int]] = {}
    for index, record in enumerate(records):
        content = (record.get("message") or {}).get("content", [])
        blocks = content if isinstance(content, list) else []
        if record.get("type") == "assistant":
            for block in blocks:
                if not isinstance(block, dict) or block.get("type") != "tool_use":
                    continue
                if block.get("name") == "Agent":
                    requests.append(
                        (block.get("id"), (block.get("input") or {}).get("subagent_type"), index)
                    )
                elif block.get("name") == "StructuredOutput" and block.get("input") == result.get(
                    "structured_output"
                ):
                    outputs.append(index)
        if record.get("type") == "attachment":
            delivered = _rendered_completion(record)
            if delivered:
                delivered_call, delivered_child = delivered
                receipts[delivered_call] = (delivered_child, index)
        if record.get("type") != "user":
            continue
        native = record.get("toolUseResult")
        if isinstance(native, dict) and native.get("agentId"):
            for block in blocks:
                if (
                    isinstance(block, dict)
                    and block.get("type") == "tool_result"
                    and not block.get("is_error")
                ):
                    identifier = block.get("tool_use_id")
                    launches[identifier] = native["agentId"]
                    if native.get("status") == "completed":
                        receipts[identifier] = (native["agentId"], index)
        text = (
            content
            if isinstance(content, str)
            else "\n".join(
                block.get("text", "")
                for block in blocks
                if isinstance(block, dict) and block.get("type") == "text"
            )
        )
        if text.lstrip().startswith("<task-notification>"):
            tags = {
                name: re.search(rf"<{name}>([^<]*)</{name}>", text)
                for name in ["task-id", "tool-use-id", "status"]
            }
            task, tool, status = (tags[name] for name in ["task-id", "tool-use-id", "status"])
            if task and tool and status and status.group(1).strip() == "completed":
                receipts[tool.group(1).strip()] = (task.group(1).strip(), index)
    if (
        len(requests) != 3
        or {row[1] for row in requests} != ROLES
        or len({row[0] for row in requests}) != 3
    ):
        errors.append("L3 did not execute exactly the three fixed roles")
    final = max(outputs, default=-1)
    if final < 0:
        errors.append("final structured output lacks a matching native call")
    joined = set()
    for identifier, _role, index in requests:
        receipt = receipts.get(identifier)
        if (
            not identifier
            or receipt is None
            or not index < receipt[1] < final
            or launches.get(identifier) != receipt[0]
        ):
            errors.append("specialist completion was not received before the final output")
        elif receipt[0] not in child_ids:
            errors.append("specialist completion lacks its child transcript")
        else:
            joined.add(receipt[0])
    if joined != child_ids or len(joined) != 3:
        errors.append("specialist receipts do not cover exactly three retained children")
    return errors
