"""Run one headless Claude Code session through the institutional model gateway, to learn whether that route works.

Purpose: a second fault round is to include Sonnet 4.5, which is reachable only through the gateway. The first round's
         Claude trials ran Claude Code on a subscription login; the registered runtime policy forbids a base URL or a
         token. A gateway route is therefore a different runtime, and whether Claude Code runs on it was untested.
         This script starts ONE session with the registered flags and environment switches, changed only where the
         route requires it: the gateway's address and token, and every model slot set to the one model, so that no
         other model is called. It uses an empty configuration folder (no login, no account details, no instruction
         files) and an empty working folder. It is a probe, not a registered trial, and writes nothing in the repository.
Inputs:  MGA_GATEWAY_TOKEN in the environment (never printed or written). --work DIR, a new folder outside the repository.
         --model ID as the gateway names it. Default prompt: a neutral one-word task with a one-field schema.
         --input FILE, --system FILE, --schema FILE replace the prompt, system text and answer schema (for one trial
         task). --allowed-tools LIST fills the registered allowed-tools flag (default: none, as in the first probe).
         --executable PATH (default: the first round's pinned copy if present, else the claude on PATH).
Outputs: DIR/stream.jsonl (the session's events), DIR/stderr.txt, DIR/command.json (flags, without the token),
         DIR/summary.json; a summary on stdout: exit code, the model the events report, token use, whether a result
         and a structured answer came back, and any error or refusal text (first 300 characters).
Serves:  the second-round pilot the owner approved step by step on 2026-12-05. Date: 2026-12-05.
Route:   since 2026-12-05 (#1962) the gateway's address and key come from MGA_GATEWAY_BASE_URL and
         MGA_GATEWAY_TOKEN; the runs recorded on 2026-12-05 used a fixed address and another key variable.
Usage:   uv run python scripts/adhoc/probe_claude_code_through_gateway_20261205.py --work DIR [--model claude-sonnet-4-5]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
POLICY = ROOT / "provenance/prereg/claude_runtime_policy_v1.json"
def gateway_address() -> str:
    """The gateway's address, from the environment."""
    address = os.environ.get("MGA_GATEWAY_BASE_URL", "").strip().rstrip("/")
    if not address.startswith(("https://", "http://127.0.0.1:")):  # the second is the local logging forwarder
        raise SystemExit("MGA_GATEWAY_BASE_URL is not set to an https address or a local forwarder")
    return address
PROMPT = "Reply with the single word ready."
SYSTEM = "You answer in the requested format."
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["word"], "properties": {"word": {"type": "string"}}}
MODEL_SLOTS = ("ANTHROPIC_MODEL", "ANTHROPIC_SMALL_FAST_MODEL", "ANTHROPIC_DEFAULT_HAIKU_MODEL", "ANTHROPIC_DEFAULT_SONNET_MODEL",
               "ANTHROPIC_DEFAULT_OPUS_MODEL")


def main() -> int:
    """Run the session and summarize it."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--model", default="claude-sonnet-4-5")
    parser.add_argument("--input", type=Path)
    parser.add_argument("--system", type=Path)
    parser.add_argument("--schema", type=Path)
    parser.add_argument("--executable")
    parser.add_argument("--allowed-tools", default="", help="comma-separated, as the registered policy lists them for the arm; default none")
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args()
    key = os.environ.get("MGA_GATEWAY_TOKEN")
    if not key:
        raise SystemExit("MGA_GATEWAY_TOKEN is not set")
    work = args.work.resolve()
    if ROOT in work.parents or work == ROOT:
        raise SystemExit("--work must be outside the repository")
    if work.exists() and any(work.iterdir()):
        raise SystemExit(f"{work} is not empty")
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    pinned = Path(policy["binary"]["pinned_copy"]).expanduser()
    executable = args.executable or (str(pinned) if pinned.exists() else shutil.which("claude"))
    if not executable:
        raise SystemExit("no claude executable found")

    for name in ("config", "cwd"):
        (work / name).mkdir(parents=True)
    (work / "settings.json").write_text(json.dumps(policy["settings"]), encoding="utf-8")
    (work / "mcp.json").write_text(json.dumps({"mcpServers": {}}), encoding="utf-8")
    (work / "system.txt").write_text(args.system.read_text(encoding="utf-8") if args.system else SYSTEM, encoding="utf-8")
    schema = json.loads(args.schema.read_text(encoding="utf-8")) if args.schema else SCHEMA
    (work / "schema.json").write_text(json.dumps(schema), encoding="utf-8")
    prompt = args.input.read_text(encoding="utf-8") if args.input else PROMPT
    (work / "input.txt").write_text(prompt, encoding="utf-8")

    session = str(uuid.uuid4())
    values = {"<work>/settings.json": str(work / "settings.json"), "<work>/mcp.json": str(work / "mcp.json"), "<allowed_tools[role]>": args.allowed_tools,
              "<registered model id>": args.model, "<host-assigned uuid4>": session, "<work>/system.txt": str(work / "system.txt"),
              "<work>/schema.json contents>": json.dumps(schema)}
    command = [executable] + [values.get(flag, flag) for flag in policy["command"]["flags"]]
    if any(part.startswith("<") for part in command):
        raise SystemExit("an unfilled placeholder is left in the command")

    registered = policy["environment"]
    env = {name: os.environ[name] for name in registered["keep"] if name != "CLAUDE_CONFIG_DIR" and name in os.environ}
    env.update(registered["set"])
    env["CLAUDE_CONFIG_DIR"] = str(work / "config")
    route = {"ANTHROPIC_BASE_URL": gateway_address(), **dict.fromkeys(MODEL_SLOTS, args.model)}
    env.update(route)
    env["ANTHROPIC_AUTH_TOKEN"] = key
    (work / "command.json").write_text(json.dumps({
        "executable": executable, "command": command[1:], "session_id": session,
        "environment_from_registered_policy": sorted(registered["set"]), "environment_added_for_the_gateway_route": {**route, "ANTHROPIC_AUTH_TOKEN": "<not recorded>"},
        "registered_unset_names_this_route_sets": sorted(set(registered["unset"]) & (route.keys() | {"ANTHROPIC_AUTH_TOKEN"})),
    }, indent=1) + "\n", encoding="utf-8")

    try:
        ran = subprocess.run(command, input=prompt, cwd=work / "cwd", env=env, capture_output=True, text=True, timeout=args.timeout)  # noqa: S603
        code, out, err = ran.returncode, ran.stdout, ran.stderr
    except subprocess.TimeoutExpired as error:
        code, out, err = None, (error.stdout or b"").decode() if isinstance(error.stdout, bytes) else (error.stdout or ""), "TIMEOUT"
    out, err = out.replace(key, "<token>"), err.replace(key, "<token>")
    (work / "stream.jsonl").write_text(out, encoding="utf-8")
    (work / "stderr.txt").write_text(err, encoding="utf-8")

    events = []
    for line in out.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            continue
    init = next((event for event in events if event.get("type") == "system" and event.get("subtype") == "init"), {})
    assistants = [event["message"] for event in events if event.get("type") == "assistant" and isinstance(event.get("message"), dict)]
    result = next((event for event in reversed(events) if event.get("type") == "result"), {})
    summary = {
        "exit_code": code, "events": len(events), "event_types": sorted({str(event.get("type")) for event in events}),
        "init_model": init.get("model"), "init_tools": init.get("tools"), "init_mcp_servers": init.get("mcp_servers"),
        "models_in_assistant_messages": sorted({str(message.get("model")) for message in assistants}),
        "stop_reasons": sorted({str(message.get("stop_reason")) for message in assistants}),
        "result_subtype": result.get("subtype"), "result_is_error": result.get("is_error"),
        "structured_output": result.get("structured_output"), "result_text": str(result.get("result", ""))[:300],
        "models_billed": sorted((result.get("modelUsage") or {}).keys()), "usage": result.get("usage"),
        "cost_usd_reported": result.get("total_cost_usd"), "num_turns": result.get("num_turns"),
        "stderr_first_300": err[:300],
    }
    (work / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0 if code == 0 and result and not result.get("is_error") else 1


if __name__ == "__main__":
    raise SystemExit(main())
