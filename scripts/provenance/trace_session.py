#!/usr/bin/env python3
"""Deposit a harness session's traces: the model-call log beside the tool-call log (#727).

The hook (``harness_trace_hook.py``) writes one record per tool call as the session runs.
This script closes the pair at the end of a run: it copies the harness's own session
transcript -- the only place the model id and the prompt/response payloads exist -- into
the same trace directory and derives from it a **model-call log** and a **summary** that
are safe to deposit.

    data/provenance/harness_traces/<session_id>/
        tool_calls.jsonl      written live by the hook (hashes + redacted summaries)
        transcript.jsonl      the harness transcript, copied verbatim (payloads; LOCAL ONLY)
        model_calls.jsonl     one record per assistant message: ts, model, request id,
                              content block types, tool_use names, usage -- no text
        session_summary.json  session id, models used with counts, n assistant messages,
                              n tool_use blocks, n user turns, first/last timestamps,
                              tool-call log size, redacted transcript path

``transcript.jsonl`` carries prompts and outputs in full and stays under ``data/`` (local,
gitignored). What a registered activity deposits is ``model_calls.jsonl`` +
``session_summary.json`` + ``tool_calls.jsonl``; the transcript is retained for anyone
with access to the machine, and its SHA-256 is in the summary so the deposit can be
checked against it.

Human interventions are the user turns in the transcript that are neither tool results
nor harness-injected (compaction summaries, task notifications, system reminders). The
count is a heuristic; the analyst confirms each one when tagging ``HUMAN_DECISION`` in the
manifest (the class the manifests already use). Nothing here interprets them.

Usage::

    uv run python scripts/provenance/trace_session.py --transcript ~/.claude/projects/<slug>/<session>.jsonl
    uv run python scripts/provenance/trace_session.py --session <session_id>   # transcript path from the tool-call log
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = REPO_ROOT / "data" / "provenance" / "harness_traces"


def _expand(path: str) -> Path:
    return Path(os.path.expanduser(path))


def transcript_path_from_tool_log(root: Path, session_id: str) -> Path:
    log = root / session_id / "tool_calls.jsonl"
    if not log.exists():
        raise SystemExit(f"no tool-call log at {log}; pass --transcript explicitly")
    for line in log.read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if rec.get("transcript_path"):
            return _expand(rec["transcript_path"])
    raise SystemExit(f"{log} carries no transcript_path; pass --transcript explicitly")


def read_transcript(path: Path) -> list[dict[str, Any]]:
    records = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{path}:{n}: not JSON ({exc})") from exc
    return records


def input_sha256(obj: Any) -> str | None:
    """SHA-256 of the canonical JSON of a tool input -- identical to the hook's."""
    if obj is None:
        return None
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


#: A user turn whose text starts like this was injected by the harness, not typed by a person.
INJECTED_RE = re.compile(r"^\s*(<system-reminder>|\[SYSTEM NOTIFICATION|<task-notification>|This session is being continued)")


def is_injected_user_turn(r: dict[str, Any]) -> bool:
    if r.get("isCompactSummary") or r.get("isVisibleInTranscriptOnly"):
        return True
    content = (r.get("message") or {}).get("content")
    text = content if isinstance(content, str) else " ".join(
        b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"
    ) if isinstance(content, list) else ""
    return bool(INJECTED_RE.match(text))


def model_calls(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One record per assistant message, payload-free."""
    out = []
    for r in records:
        if r.get("type") != "assistant":
            continue
        msg = r.get("message") or {}
        content = msg.get("content")
        blocks = content if isinstance(content, list) else []
        out.append(
            {
                "ts": r.get("timestamp"),
                "uuid": r.get("uuid"),
                "agent_id": r.get("agentId"),
                "is_synthetic": msg.get("model") == "<synthetic>",
                "request_id": r.get("requestId"),
                "model": msg.get("model"),
                "stop_reason": msg.get("stop_reason"),
                "content_types": [b.get("type") for b in blocks if isinstance(b, dict)],
                "tool_use": [b.get("name") for b in blocks if isinstance(b, dict) and b.get("type") == "tool_use"],
                "tool_use_ids": [b.get("id") for b in blocks if isinstance(b, dict) and b.get("type") == "tool_use"],
                # Same canonical JSON as the hook's input_sha256, so a deposited model-call
                # record joins a deposited tool-call record on the hash.
                "tool_use_input_sha256": [
                    input_sha256(b.get("input")) for b in blocks if isinstance(b, dict) and b.get("type") == "tool_use"
                ],
                "usage": msg.get("usage"),
            }
        )
    return out


def summarize(session_id: str, records: list[dict[str, Any]], calls: list[dict[str, Any]], transcript: Path, tool_log: Path | None) -> dict[str, Any]:
    models = Counter(c["model"] for c in calls if c.get("model"))
    user_turns = [r for r in records if r.get("type") == "user"]
    # A user turn that is a tool_result is the harness talking to itself, not a person;
    # so is a compaction summary, a task notification or a system reminder (#797). What is
    # left is the HEURISTIC human count the analyst confirms when tagging HUMAN_DECISION.
    not_tool_result = [
        r for r in user_turns
        if isinstance((r.get("message") or {}).get("content"), str)
        or not any(isinstance(b, dict) and b.get("type") == "tool_result" for b in (r.get("message") or {}).get("content") or [])
    ]
    injected = [r for r in not_tool_result if is_injected_user_turn(r)]
    human_turns = [r for r in not_tool_result if not is_injected_user_turn(r)]
    timestamps = sorted(r["timestamp"] for r in records if r.get("timestamp"))
    n_tool_log = sum(1 for _ in tool_log.read_text(encoding="utf-8").splitlines()) if tool_log and tool_log.exists() else 0
    return {
        "session_id": session_id,
        "transcript_sha256": hashlib.sha256(transcript.read_bytes()).hexdigest(),
        "transcript_path": str(transcript).replace(os.path.expanduser("~"), "~"),
        "models": dict(models.most_common()),
        "n_assistant_messages": len(calls),
        "n_tool_use_blocks": sum(len(c["tool_use"]) for c in calls),
        "n_user_turns": len(user_turns),
        "n_human_turns": len(human_turns),
        "n_injected_user_turns": len(injected),
        "n_tool_call_log_records": n_tool_log,
        "first_ts": timestamps[0] if timestamps else None,
        "last_ts": timestamps[-1] if timestamps else None,
    }


def deposit(transcript: Path, root: Path, session_id: str | None = None) -> Path:
    """Deposit parent and child transcripts, keeping child prompts out of human counts."""
    records = read_transcript(transcript)
    sid = session_id or next((r.get("sessionId") or r.get("session_id") for r in records if r.get("sessionId") or r.get("session_id")), None) or transcript.stem
    out = root / sid
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(transcript, out / "transcript.jsonl")
    calls = model_calls(records)
    parent_call_count = len(calls)
    children = []
    child_dir = transcript.parent / transcript.stem / "subagents"
    for child in sorted(child_dir.glob("agent-*.jsonl")):
        # File discovery is limited to this session; siblings are separate experiments.
        child_records = read_transcript(child)
        child_calls = model_calls(child_records)
        agent_id = child.stem.removeprefix("agent-")
        child_sha = hashlib.sha256(child.read_bytes()).hexdigest()
        for call in child_calls:
            call["agent_id"] = call.get("agent_id") or agent_id
            call["source_transcript_sha256"] = child_sha
        calls.extend(child_calls)
        destination = out / "subagents" / child.name
        destination.parent.mkdir(exist_ok=True)
        shutil.copyfile(child, destination)
        children.append({"agent_id": agent_id, "sha256": child_sha, "model_calls": len(child_calls)})
    with (out / "model_calls.jsonl").open("w", encoding="utf-8") as fh:
        for c in calls:
            fh.write(json.dumps(c, ensure_ascii=False) + "\n")
    summary = summarize(sid, records, calls, transcript, out / "tool_calls.jsonl")
    summary["n_primary_model_calls"] = parent_call_count
    summary["n_child_model_calls"] = len(calls) - parent_call_count
    summary["child_transcripts"] = children
    summary["n_synthetic_messages"] = sum(bool(call["is_synthetic"]) for call in calls)
    (out / "session_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--transcript", type=str, help="path to the harness session transcript (.jsonl)")
    ap.add_argument("--session", type=str, help="session id; the transcript path is read from its tool-call log")
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    args = ap.parse_args(argv)
    if not args.transcript and not args.session:
        ap.error("give --transcript or --session")
    transcript = _expand(args.transcript) if args.transcript else transcript_path_from_tool_log(args.root, args.session)
    if not transcript.exists():
        print(f"transcript not found: {transcript}", file=sys.stderr)
        return 2
    out = deposit(transcript, args.root, args.session)
    summary = json.loads((out / "session_summary.json").read_text(encoding="utf-8"))
    print(
        f"deposited {out}: models {summary['models']}, {summary['n_assistant_messages']} assistant messages, "
        f"{summary['n_tool_use_blocks']} tool_use blocks, {summary['n_human_turns']} human turns, "
        f"{summary['n_tool_call_log_records']} tool-call log records"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
