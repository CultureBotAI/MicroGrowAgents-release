"""Compare a session's recorded replies with the output tokens its CLI result reports.

Purpose: a reply cut before its first content block leaves no record in native.jsonl; the difference between the
         reported total and the sum over recorded replies shows whether a request is missing (#1994). Also lists the
         field names, stop reason and output tokens of each StructuredOutput call. No prompt, answer or evidence text.
Inputs:  one or more session folders holding native.jsonl, stream.jsonl and record.json. Read only; no model call.
Outputs: JSON lines on stdout.
Serves:  #1994, #1996 and #1998 (first used for PR #1993). Date: 2026-12-07.
Usage:   uv run python scripts/adhoc/compare_recorded_and_reported_output_tokens_20261207.py SESSION_DIR [SESSION_DIR ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


for folder in sys.argv[1:]:
    work = Path(folder)
    recorded: dict[str, int] = {}
    structured = []
    for index, row in enumerate(rows(work / "native.jsonl")):
        message = row.get("message") or {}
        if row.get("type") != "assistant" or not message.get("id"):
            continue
        usage = message.get("usage") or {}
        recorded[message["id"]] = usage.get("output_tokens") or 0
        for part in message.get("content") or []:
            if part.get("type") == "tool_use" and part.get("name") == "StructuredOutput":
                structured.append({"at": index, "stop_reason": message.get("stop_reason"),
                                   "output_tokens": usage.get("output_tokens"), "fields": sorted(part.get("input") or {})})
    result = [event for event in rows(work / "stream.jsonl") if event.get("type") == "result"][-1]
    reported = (result.get("usage") or {}).get("output_tokens")
    print(json.dumps({
        "session": work.name, "status": json.loads((work / "record.json").read_text()).get("status"),
        "replies_recorded": len(recorded), "recorded_output_tokens": sum(recorded.values()),
        "reported_output_tokens": reported, "difference": reported - sum(recorded.values()),
        "structured_output_calls": structured, "result_stop_reason": result.get("stop_reason"),
        "result_subtype": result.get("subtype"),
    }))
