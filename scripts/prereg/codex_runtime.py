"""Account-authenticated Codex execution and native evidence certification.

No provider SDK or API key is used. CLI MCP item identities and native Code Mode
call identities are separate; audit each channel and join MCP/server receipts by
the complete argument/result multiset, never by inventing a shared call ID.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import Any

DISABLED = (
    "shell_tool unified_exec multi_agent apps plugins remote_plugin browser_use "
    "browser_use_external computer_use view_image image_generation memories hooks "
    "goals sleep_tool tool_suggest skill_search workspace_dependencies "
    "unbounded_connection_retries"
).split()

NO_HOST_DIAGNOSTIC = (
    "Code Mode is unavailable because code-mode host is disabled. Code mode will fail "
    "closed; enable `features.code_mode_host` and install `codex-code-mode-host`."
)


def value_hash(value: Any) -> str:
    """Hash JSON consistently with the bounded evidence server's receipts."""
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read a retained event stream strictly; malformed lines are audit failures."""
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def model_calls(native: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize observed native responses; never infer their model from a request."""
    model = None
    calls = []
    pending_tools = []
    for line, record in enumerate(native, 1):
        item = record.get("payload", {})
        if record.get("type") == "turn_context":
            model = item.get("model")
        elif record.get("type") == "response_item" and item.get("type") in {
            "function_call",
            "custom_tool_call",
        }:
            pending_tools.append(item.get("name"))
        elif record.get("type") == "token_usage_record":
            calls.append(
                {
                    "model": model,
                    "response_id": item.get("response_id"),
                    "session_id": item.get("thread_id"),
                    "usage": item.get("usage"),
                    "tool_use": pending_tools,
                    "native_line": line,
                    "scope": "Native response and direct Code Mode tools; nested MCP coverage is audited separately.",
                }
            )
            pending_tools = []
    return calls


def make_command(
    work: Path,
    *,
    model: str,
    arm: str,
    server: list[str],
    tools: list[str],
    executable: str = "codex",
    effort: str = "high",
    catalog: Path | None = None,
    registered_surface: bool = False,
) -> list[str]:
    """Isolate configuration and expose only the registered MCP server, if any."""
    enabled = arm in {"L2", "L3"}
    command = [
        executable,
        "exec",
        "--ignore-user-config",
        "--ignore-rules",
        "--skip-git-repo-check",
        "--sandbox",
        "read-only",
        "--model",
        model,
        "-C",
        str(work / "cwd"),
        "--json",
        "--output-schema",
        str(work / "schema.json"),
        "--output-last-message",
        str(work / "answer.json"),
    ]
    for feature in DISABLED:
        command += ["--disable", feature]
    command += [
        "--enable" if enabled else "--disable",
        "code_mode_host",
        "--enable",
        "skip_host_skill_discovery",
    ]
    settings = {
        "model_provider": '"openai"',
        "model_reasoning_effort": json.dumps(effort),
        "project_doc_max_bytes": "0",
        "developer_instructions": '""',
        "web_search": '"disabled"',
        "suppress_unstable_features_warning": "true",
        "model_instructions_file": json.dumps(str(work / "system.txt")),
        "mcp_servers": (
            "{evidence={command="
            + json.dumps(server[0])
            + ",args="
            + json.dumps(server[1:])
            + ",required=true,tool_timeout_sec=1200}}"
            if enabled
            else "{}"
        ),
    }
    for key, value in settings.items():
        command += ["-c", f"{key}={value}"]
    if catalog is not None:
        for feature in (
            "deferred_executor",
            "request_permissions_tool",
            "token_budget",
            "current_time_reminder",
        ):
            command += ["--disable", feature]
        command += ["--enable", "executed_tool_call_metadata"]
        command += [
            "-c",
            "model_catalog_json=" + json.dumps(str(catalog)),
            "-c",
            "tools.update_plan.enabled=false",
            "-c",
            "tools.experimental_request_user_input.enabled=false",
        ]
    if registered_surface:
        if catalog is None:
            raise ValueError("registered surface requires a pinned model catalog")
        for feature in ("multi_agent_v2", "multi_agent_mode", "code_mode"):
            command += ["--disable", feature]
        command += ["--enable" if enabled else "--disable", "code_mode_only"]
    if enabled:
        for name in tools:
            # These two bounded operations were explicitly authorized by the owner.
            # They create isolated artifacts/child sessions, so do not mislabel
            # them read-only merely to avoid an interactive approval requirement.
            mode = (
                "approve"
                if name in {"delegate_specialist", "interpret_experimental_results"}
                else "auto"
            )
            command += ["-c", f'mcp_servers.evidence.tools.{name}.approval_mode="{mode}"']
    return command + ["-"]


def inspect_injected_context(
    native: list[dict[str, Any]],
    expected_prompt: str | None = None,
) -> dict[str, Any]:
    """Inspect native Codex rollout records for host-injected AGENTS.md or skills context (#1206).

    Codex CLI 0.154.0 reads ``~/.codex/AGENTS.md`` and ``~/.codex/skills`` from the default
    ``CODEX_HOME`` even when ``--ignore-user-config``, ``--ignore-rules``,
    ``-c project_doc_max_bytes=0`` and ``--enable skip_host_skill_discovery`` are passed.
    This helper summarizes any injected ``agents_md`` or ``host_skills`` items and checks
    whether user-role task messages match ``expected_prompt`` when supplied.
    """
    agents_md_item_texts: list[str] = []
    host_skills_item_texts: list[str] = []
    user_task_texts: list[str] = []
    world_agents_md_text: str | None = None
    world_host_skills_body: str | None = None

    for record in native:
        rtype = record.get("type")
        payload = record.get("payload") or {}
        if rtype == "response_item" and payload.get("type") == "message":
            role = payload.get("role")
            meta = payload.get("internal_chat_message_metadata_passthrough") or {}
            kinds = set(meta.get("content_item_kinds") or [])
            contents = [
                c.get("text", "")
                for c in (payload.get("content") or [])
                if isinstance(c, dict) and isinstance(c.get("text"), str)
            ]
            if "agents_md.instructions" in kinds or any(
                t.startswith("# AGENTS.md instructions") for t in contents
            ):
                for t in contents:
                    if t.startswith("# AGENTS.md instructions"):
                        agents_md_item_texts.append(t)
            if "host_skills.instructions" in kinds or any(
                t.startswith("<skills_instructions>") for t in contents
            ):
                for t in contents:
                    if t.startswith("<skills_instructions>"):
                        host_skills_item_texts.append(t)
            if role == "user":
                for t in contents:
                    if not t.startswith("# AGENTS.md instructions") and not t.startswith(
                        "<environment_context>"
                    ):
                        user_task_texts.append(t)
        elif rtype == "world_state":
            state = payload.get("state") or {}
            agents_md = state.get("agents_md")
            if isinstance(agents_md, dict) and isinstance(agents_md.get("text"), str):
                if agents_md["text"]:
                    world_agents_md_text = agents_md["text"]
            host_skills = state.get("host_skills")
            if isinstance(host_skills, dict) and isinstance(host_skills.get("body"), str):
                if host_skills["body"]:
                    world_host_skills_body = host_skills["body"]

    agents_md_injected = bool(agents_md_item_texts or world_agents_md_text)
    host_skills_injected = bool(host_skills_item_texts or world_host_skills_body)
    item_bytes = len(agents_md_item_texts[0].encode("utf-8")) if agents_md_item_texts else 0
    world_bytes = len(world_agents_md_text.encode("utf-8")) if world_agents_md_text else 0
    prompt_matches = (
        (user_task_texts == [expected_prompt]) if expected_prompt is not None else None
    )
    return {
        "agents_md_injected": agents_md_injected,
        "agents_md_item_bytes": item_bytes,
        "agents_md_world_bytes": world_bytes,
        "agents_md_sha256": (
            hashlib.sha256(agents_md_item_texts[0].encode("utf-8")).hexdigest()
            if agents_md_item_texts
            else None
        ),
        "host_skills_injected": host_skills_injected,
        "host_skills_item_bytes": (
            len(host_skills_item_texts[0].encode("utf-8")) if host_skills_item_texts else 0
        ),
        "user_task_message_count": len(user_task_texts),
        "prompt_matches_expected": prompt_matches,
    }


def audit_session(
    stream: list[dict[str, Any]],
    native: list[dict[str, Any]],
    receipts: list[dict[str, Any]],
    *,
    model: str,
    cli_version: str,
    arm: str,
    allowed_tools: set[str],
    answer: Any,
    effort: str = "high",
    allow_empty_discovery: bool = False,
    enforce_clean_context: bool = False,
    expected_prompt: str | None = None,
) -> dict[str, Any]:
    """Reject substituted models, unsupported tools, missing joins or final outputs."""
    errors: list[str] = []
    threads = [r.get("thread_id") for r in stream if r.get("type") == "thread.started"]
    thread = threads[0] if len(threads) == 1 else None
    metas = [r["payload"] for r in native if r.get("type") == "session_meta"]
    if (
        len(metas) != 1
        or not thread
        or any(
            metas[0].get(k) != v
            for k, v in {
                "id": thread,
                "cli_version": cli_version,
                "model_provider": "openai",
                "source": "exec",
            }.items()
        )
    ):
        errors.append("native session identity/provider/CLI mismatch")
    contexts = [r["payload"] for r in native if r.get("type") == "turn_context"]
    if not contexts or any(
        c.get("model") != model
        or c.get("effort") != effort
        or c.get("approval_policy") != "never"
        or c.get("sandbox_policy", {}).get("type") != "read-only"
        for c in contexts
    ):
        errors.append("native model or runtime controls differ from registration")
    completed = [r for r in stream if r.get("type") == "turn.completed"]
    if len(completed) != 1 or not any(
        r.get("payload", {}).get("type") == "task_complete" for r in native
    ):
        errors.append("missing unique CLI/native completion")
    if any(r.get("type") in {"error", "turn.failed"} for r in stream):
        errors.append("CLI reports execution failure")
    responses = [r["payload"] for r in native if r.get("type") == "token_usage_record"]
    response_ids = [r.get("response_id") for r in responses]
    if (
        not responses
        or not all(response_ids)
        or len(set(response_ids)) != len(response_ids)
        or any(r.get("thread_id") != thread for r in responses)
    ):
        errors.append("native model response identities incomplete")
    usage = {
        k: sum(r.get("usage", {}).get(k, 0) for r in responses)
        for k in ("input_tokens", "output_tokens")
    }
    if len(completed) == 1 and any(usage[k] != completed[0].get("usage", {}).get(k) for k in usage):
        errors.append("native/CLI usage totals disagree")
    calls: dict[str, dict[str, Any]] = {}
    results: Counter[str] = Counter()
    final: list[str] = []
    tool_arm = arm in {"L2", "L3"}
    for record in native:
        if record.get("type") != "response_item":
            continue
        item = record["payload"]
        kind = item.get("type", "")
        if kind in {"function_call", "custom_tool_call"}:
            cid = item.get("call_id")
            if not cid or cid in calls:
                errors.append("duplicate or missing native tool call ID")
            calls[cid] = item
            if not tool_arm or item.get("name") not in {"exec", "wait"}:
                errors.append("unregistered native tool: " + str(item.get("name")))
        elif kind in {"function_call_output", "custom_tool_call_output"}:
            results[item.get("call_id")] += 1
        elif (
            kind == "message"
            and item.get("role") == "assistant"
            and item.get("phase") == "final_answer"
        ):
            final.append("".join(c.get("text", "") for c in item.get("content", [])))
    if Counter(calls.keys()) != results:
        errors.append("native tool request/result join is incomplete")
    try:
        if len(final) != 1 or json.loads(final[0]) != answer:
            errors.append("native final response differs from deposited answer")
    except json.JSONDecodeError:
        errors.append("native final response is not JSON")
    started: dict[str, dict[str, Any]] = {}
    finished: set[str] = set()
    observed: Counter[tuple[str, str, str]] = Counter()
    messages: list[str] = []
    diagnostics: list[str] = []
    discovery_calls = 0
    discovery_keys = {
        "list_mcp_resources": "resources",
        "list_mcp_resource_templates": "resourceTemplates",
    }
    turn_starts = [i for i, r in enumerate(stream) if r.get("type") == "turn.started"]
    for index, record in enumerate(stream):
        kind = record.get("type")
        item = record.get("item", {})
        if kind not in {"item.started", "item.completed"}:
            continue
        if item.get("type") == "agent_message" and kind == "item.completed":
            messages.append(item.get("text", ""))
        elif (
            item.get("type") == "error"
            and kind == "item.completed"
            and item.get("message") == NO_HOST_DIAGNOSTIC
            and cli_version == "0.154.0"
            and arm in {"L0", "L1"}
            and not calls
            and not receipts
            and not diagnostics
            and len(turn_starts) == 1
            and index < turn_starts[0]
        ):
            # The host is deliberately unavailable in no-tool arms (#854).
            # Retain only this exact startup diagnostic; other errors still fail.
            diagnostics.append(NO_HOST_DIAGNOSTIC)
        elif item.get("type") == "mcp_tool_call":
            iid = item.get("id")
            discovery = (
                allow_empty_discovery
                and tool_arm
                and cli_version == "0.154.0"
                and item.get("server") == "codex"
                and item.get("tool") in discovery_keys
                and item.get("arguments") == {}
            )
            if not discovery and (
                not tool_arm
                or item.get("server") != "evidence"
                or item.get("tool") not in allowed_tools
            ):
                errors.append("unregistered MCP call")
            if kind == "item.started":
                if not iid or iid in started:
                    errors.append("duplicate or missing MCP item ID")
                started[iid] = item
                continue
            if (
                iid in finished
                or iid not in started
                or any(started[iid].get(k) != item.get(k) for k in ("server", "tool", "arguments"))
            ):
                errors.append("MCP request/completion join differs")
            finished.add(iid)
            try:
                content = item["result"]["content"]
                if len(content) != 1 or content[0]["type"] != "text":
                    raise ValueError("unexpected content")
                value = json.loads(content[0]["text"])
                if discovery:
                    if (
                        value != {discovery_keys[item["tool"]]: []}
                        or item.get("error") is not None
                        or item.get("status") != "completed"
                        or item["result"].get("isError", False)
                    ):
                        errors.append("discovery did not return the registered empty result")
                    discovery_calls += 1
                else:
                    observed[(item["tool"], value_hash(item["arguments"]), value_hash(value))] += 1
            except (KeyError, TypeError, ValueError):
                errors.append("MCP completion lacks the bounded server result")
        elif item.get("type") not in {"reasoning", "agent_message"}:
            errors.append("unexpected CLI item: " + str(item.get("type")))
    if set(started) != finished:
        errors.append("missing MCP completion")
    expected = Counter((r["tool"], r["input_sha256"], r["output_sha256"]) for r in receipts)
    if observed != expected or (observed and not calls):
        errors.append("CLI/server receipt coverage differs")
    try:
        if not messages or json.loads(messages[-1]) != answer:
            errors.append("CLI final response differs from deposited answer")
    except json.JSONDecodeError:
        errors.append("CLI final response is not JSON")
    context_audit: dict[str, Any] | None = None
    if enforce_clean_context or expected_prompt is not None:
        context_audit = inspect_injected_context(native, expected_prompt=expected_prompt)
        if enforce_clean_context:
            if context_audit["agents_md_injected"]:
                errors.append("unregistered AGENTS.md instructions injected into native session")
            if context_audit["host_skills_injected"]:
                errors.append("unregistered host skills instructions injected into native session")
            if context_audit["user_task_message_count"] != 1:
                errors.append("unexpected user task message count in native session")
        if expected_prompt is not None and not context_audit["prompt_matches_expected"]:
            errors.append("native user task prompt differs from registered input.txt")
    return {
        "errors": errors,
        "thread_id": thread,
        "model": model,
        "response_ids": response_ids,
        "usage": usage,
        "evidence_calls": sum(observed.values()),
        "runtime_diagnostics": diagnostics,
        **({"discovery_calls": discovery_calls} if allow_empty_discovery else {}),
        **({"context_audit": context_audit} if context_audit is not None else {}),
    }


def execute(
    command: list[str],
    prompt: str,
    work: Path,
    timeout: float,
    *,
    child: bool = False,
    dispatch_trace: bool = False,
    deadline: float | None = None,
    codex_home: Path | None = None,
) -> int:
    """Retain streams and enforce the absolute wall deadline, including host sleep."""
    from codex_process_cleanup import SessionCleanupError, process_snapshot, terminate_owned_session

    wall_deadline = time.time() + timeout if deadline is None else deadline
    env = dict(os.environ, MGA_PROVENANCE="off")
    if codex_home is not None:
        env["CODEX_HOME"] = str(codex_home)
    if dispatch_trace:
        env["CODEX_ROLLOUT_TRACE_ROOT"] = str(work / "trace")
    with (
        tempfile.TemporaryFile(mode="w+", encoding="utf-8") as stdin,
        (work / "stream.jsonl").open("x") as stdout,
        (work / "stderr.txt").open("x") as stderr,
    ):
        # The retained input.txt already pins these bytes. A file-backed stdin
        # delivers them once without blocking deadline checks on a full pipe.
        stdin.write(prompt)
        stdin.seek(0)
        if time.time() >= wall_deadline:
            raise subprocess.TimeoutExpired(command, timeout)
        if not child:
            process_snapshot()  # Fail before any model call if cleanup cannot inspect ownership.
        process = subprocess.Popen(
            command,
            stdin=stdin,
            stdout=stdout,
            stderr=stderr,
            text=True,
            cwd=work / "cwd",
            env=env,
            start_new_session=not child,
        )
        cleaned = False

        def retain_cleanup_failure(exc: SessionCleanupError) -> None:
            with (work / "cleanup_failure.json").open("x") as stream:
                json.dump({"session_id": process.pid, "error": str(exc)}, stream)
                stream.write("\n")

        try:
            while True:
                remaining = wall_deadline - time.time()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, timeout)
                try:
                    process.wait(timeout=min(0.25, remaining))
                except subprocess.TimeoutExpired:
                    continue
                if time.time() > wall_deadline:
                    raise subprocess.TimeoutExpired(command, timeout)
                break
        except subprocess.TimeoutExpired:
            try:
                if child:
                    process.kill()
                else:
                    terminate_owned_session(process.pid)
                    cleaned = True
            except ProcessLookupError:
                # A late completion may already have removed the process group.
                pass
            except SessionCleanupError as exc:
                retain_cleanup_failure(exc)
                cleaned = True
            process.wait()
            raise
        finally:
            if not child and not cleaned:
                try:
                    terminate_owned_session(process.pid)
                except SessionCleanupError as exc:
                    retain_cleanup_failure(exc)
                    raise
    return process.returncode


def retain_native(
    work: Path,
    sessions: Path | None = None,
    *,
    codex_home: Path | None = None,
) -> Path:
    """Copy the unique native rollout identified by the CLI's emitted thread ID."""
    threads = [
        r["thread_id"]
        for r in read_jsonl(work / "stream.jsonl")
        if r.get("type") == "thread.started"
    ]
    if len(threads) != 1:
        raise ValueError("exactly one fresh Codex thread is required")
    if sessions is not None:
        root = sessions
    elif codex_home is not None:
        root = codex_home / "sessions"
    else:
        root = Path.home() / ".codex/sessions"
    paths = list(root.rglob(f"rollout-*-{threads[0]}.jsonl"))
    if len(paths) != 1:
        raise ValueError("unique native Codex rollout not located")
    target = work / "native.jsonl"
    if target.exists():
        raise FileExistsError("native deposit already exists")
    shutil.copyfile(paths[0], target)
    return target
