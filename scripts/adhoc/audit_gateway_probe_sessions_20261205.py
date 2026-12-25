"""Replay saved gateway-route sessions through the audit the pilot runner applies, and search them for the token.

Purpose: before a paid canary, show that sessions the probe script saved on 2026-12-05 come out as the pilot runner
         (scripts/fault_round2/) would classify them: the registered claude_session_audit.audit_session with the
         gateway policy, the effort the route file says Claude Code records for the model, and the route's
         request-id check. With --registered it runs the registered policy and effort "high" instead, which is how
         the one objection to the Sonnet session (its recorded effort) was found. It also counts the files that hold
         the gateway token or its first or last 10 characters, in case a shortened form is stored. Calls no model.
Inputs:  one or more probe session folders (stream.jsonl, system.txt, input.txt, schema.json, command.json,
         config/projects/*/<session>.jsonl). MGA_GATEWAY_TOKEN in the environment for the token search (optional;
         never printed).
Outputs: JSON on stdout: per session the audit's errors, violations, refusals, status, route errors and token counts.
Serves:  issue #1962. Date: 2026-12-05.
Usage:   uv run python scripts/adhoc/audit_gateway_probe_sessions_20261205.py [--registered] DIR [DIR...]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(ROOT / "scripts/fault_round2"))
import claude_runtime  # noqa: E402
import claude_session_audit  # noqa: E402
import gateway_runtime  # noqa: E402


def token_files(folder: Path, token: str) -> dict[str, int]:
    """How many files under a folder hold the token, its first 10 or its last 10 characters."""
    needles = {"whole": token.encode(), "first_10": token[:10].encode(), "last_10": token[-10:].encode()}
    counts = dict.fromkeys(needles, 0)
    files = 0
    for path in folder.rglob("*"):
        if path.is_file() and not path.is_symlink():
            files += 1
            data = path.read_bytes()
            for name, needle in needles.items():
                counts[name] += needle in data
    return {"files_searched": files, **counts}


def main() -> int:
    """Audit each folder and print what the audit says."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--registered", action="store_true")
    parser.add_argument("folders", nargs="+", type=Path)
    args = parser.parse_args()
    policy = claude_runtime.load_policy() if args.registered else gateway_runtime.load_policy()
    token = os.environ.get(gateway_runtime.KEY_ENV, "")
    found = {}
    for folder in args.folders:
        command = json.loads((folder / "command.json").read_text())
        flags = command["command"]
        session = command["session_id"]
        model = flags[flags.index("--model") + 1]
        tools = flags[flags.index("--allowedTools") + 1]
        effort = "high" if args.registered else policy["route"]["recorded_effort"][model]
        stream, stream_problems = claude_runtime.read_jsonl_partial(folder / "stream.jsonl")
        natives = sorted((folder / "config/projects").glob(f"*/{session}.jsonl"))
        native, native_problems = claude_runtime.read_jsonl_partial(natives[0]) if natives else ([], ["no transcript"])
        result = next((e for e in reversed(stream) if e.get("type") == "result"), {})
        audit = claude_session_audit.audit_session(
            stream, native, [], session_id=session, model=model, effort=effort,
            cli_version=policy["binary"]["version"], role="L0",
            system=(folder / "system.txt").read_text(), prompt=(folder / "input.txt").read_text(),
            answer=result.get("structured_output"), policy=policy,
            schema=json.loads((folder / "schema.json").read_text()),
            native_complete=not native_problems,
        )
        row = {
            "model": model, "allowed_tools_flag": tools, "audited_effort": effort,
            "stream_problems": stream_problems, "native_problems": native_problems,
            "status": claude_session_audit.session_status(audit) or "clean",
            **{key: audit[key] for key in ("errors", "violations", "refusals")},
            "request_ids": len(audit["request_ids"]),
        }
        if not args.registered:
            row["route_errors"] = gateway_runtime.route_errors(audit, policy)
        if token:
            row["token"] = token_files(folder, token)
        found[folder.parent.name + "/" + folder.name] = row
    print(json.dumps(found, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
