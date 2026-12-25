#!/usr/bin/env python3
"""Claude Code hook: one JSONL record per tool call, so a session has a tool-call log (#727).

The LLM client in this system is the coding-agent harness, and until now nothing captured
what it did: the ``.claude/provenance/sessions/*/actions.jsonl`` files are self-authored
summaries at minute granularity, not traces. This hook is the cheapest correct instrument
-- the harness's own ``PreToolUse`` / ``PostToolUse`` mechanism, no SDK dependency. Wired
in ``.claude/settings.json`` (tracked), it appends one record per event to

    data/provenance/harness_traces/<session_id>/tool_calls.jsonl

(``data/`` is local-only and gitignored; ``just trace-session`` deposits a session's
traces beside its transcript when a run is to be registered).

What a record carries, and what it deliberately does not
--------------------------------------------------------
* ``ts`` (UTC ISO-8601), ``event`` (``PreToolUse`` / ``PostToolUse``), ``session_id``,
  ``cwd`` (redacted), ``tool``.
* ``input_sha256`` -- SHA-256 of the canonical JSON of ``tool_input``; and for
  ``PostToolUse`` ``output_sha256`` of ``tool_response``. Hashes, not payloads: a tool
  input can carry a credential or a manuscript excerpt, and this log is meant to be
  deposited. The transcript (captured separately by ``trace-session``) holds the payloads
  for anyone with access to it; the hash is what lets the two be joined and the log be
  checked against it.
* ``input_summary`` -- for ``Bash`` the first 120 characters of the command with the home
  directory and any ``key=value``-shaped secret redacted; for file tools the relative
  path. Enough to read the log as a narrative, not enough to leak.
* ``transcript_path`` (redacted) so ``trace-session`` can find the model-call log.

Redaction is done here, in the hook, not afterwards: absolute home-directory prefixes
become ``~``, and any token matching ``(api|token|secret|password|key)=...`` or a bearer
header is replaced by ``<redacted>`` before anything is written.

The hook never blocks: on any failure it writes nothing and exits 0, because a broken
trace must not stop the work it is tracing. ``MGA_TRACE_OFF=1`` in the environment turns
it off (it is wired for every session in this repository, on every machine). It reads the event JSON on stdin as the
harness supplies it and tolerates missing keys (a record with ``tool = null`` is a
finding about the harness, not a crash).

Standalone use (tests, dry runs)::

    echo '{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"ls"}}' \\
        | uv run python scripts/provenance/harness_trace_hook.py --root /tmp/traces
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = REPO_ROOT / "data" / "provenance" / "harness_traces"

#: ``key=value``, ``key: value``, ``Authorization: Bearer <token>`` -- the value and an
#: optional scheme word after it are consumed together, so nothing of the token survives.
SECRET_RE = re.compile(r"(?i)\b(api[_-]?key|token|secret|password|passwd|authorization|bearer)\b(\s*[:=]\s*|\s+)(?:bearer\s+)?\S+")
SUMMARY_CHARS = 120


def redact(text: str) -> str:
    """Home directory -> ``~``; credential-shaped tokens -> ``<redacted>``."""
    home = os.path.expanduser("~")
    if home and home != "~":
        text = text.replace(home, "~")
    return SECRET_RE.sub(lambda m: f"{m.group(1)}={'<redacted>'}", text)


def sha256_of(obj: Any) -> str | None:
    if obj is None:
        return None
    canonical = json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def input_summary(tool: str | None, tool_input: Any) -> str | None:
    """A redacted, truncated one-liner: the command for Bash, the path for file tools."""
    if not isinstance(tool_input, dict):
        return None
    if tool == "Bash":
        cmd = str(tool_input.get("command", ""))
        return redact(cmd)[:SUMMARY_CHARS]
    for key in ("file_path", "path", "notebook_path", "file", "table", "url", "pattern", "query"):
        if key in tool_input:
            return redact(str(tool_input[key]))[:SUMMARY_CHARS]
    return None


def make_record(event: dict[str, Any]) -> dict[str, Any]:
    tool = event.get("tool_name")
    rec: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": event.get("hook_event_name"),
        "session_id": event.get("session_id"),
        "cwd": redact(str(event["cwd"])) if event.get("cwd") else None,
        "tool": tool,
        "tool_use_id": event.get("tool_use_id"),
        "agent_id": event.get("agent_id"),
        "input_sha256": sha256_of(event.get("tool_input")),
        "input_summary": input_summary(tool, event.get("tool_input")),
        "transcript_path": redact(str(event["transcript_path"])) if event.get("transcript_path") else None,
    }
    if event.get("hook_event_name") in {"PostToolUse", "PostToolUseFailure"}:
        rec["output_sha256"] = sha256_of(event.get("tool_response"))
        rec["failed"] = event.get("hook_event_name") == "PostToolUseFailure"
    return rec


def write_record(root: Path, rec: dict[str, Any]) -> Path:
    session = rec.get("session_id") or "unknown-session"
    out = root / str(session) / "tool_calls.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="where <session_id>/tool_calls.jsonl is written")
    ap.add_argument("--strict", action="store_true", help="exit non-zero on failure (tests); the wired hook never does")
    args = ap.parse_args(argv)
    if os.environ.get("MGA_TRACE_OFF", "").strip() not in ("", "0", "false", "no"):
        return 0  # opted out: write nothing, block nothing
    try:
        raw = sys.stdin.read()
        event = json.loads(raw) if raw.strip() else {}
        if not isinstance(event, dict):
            raise ValueError("hook input is not a JSON object")
        write_record(args.root, make_record(event))
        return 0
    except Exception as exc:  # noqa: BLE001 -- a broken trace must not stop the work it traces
        if args.strict:
            print(f"harness_trace_hook: {exc}", file=sys.stderr)
            return 1
        return 0


if __name__ == "__main__":
    sys.exit(main())
