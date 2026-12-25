"""Locate each CLI output-limit message of a session relative to its replies.

Purpose: the acceptance rule (#1963) refused a session with one cut reply and two output-limit messages; this prints,
         for every meta message, what record it follows. Structural fields only: no prompt, answer or evidence text.
Inputs:  one or more session folders holding native.jsonl. Read only; no model is called.
Outputs: JSON lines on stdout.
Serves:  #1994, #1996 and #1998 (first used for PR #1993). Date: 2026-12-07.
Usage:   uv run python scripts/adhoc/locate_output_limit_messages_20261207.py SESSION_DIR [SESSION_DIR ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

for folder in sys.argv[1:]:
    rows = [json.loads(line) for line in (Path(folder) / "native.jsonl").read_text().splitlines() if line.strip()]
    by_uuid = {row.get("uuid"): (index, row) for index, row in enumerate(rows)}
    for index, row in enumerate(rows):
        message = row.get("message") or {}
        if row.get("type") == "assistant":
            usage = message.get("usage") or {}
            if message.get("stop_reason") == "max_tokens":
                print(json.dumps({"session": Path(folder).name, "at": index, "kind": "cut reply record",
                                  "message_id_tail": str(message.get("id"))[-6:], "output_tokens": usage.get("output_tokens"),
                                  "content_types": [part.get("type") for part in message.get("content") or []],
                                  "request_id_present": bool(row.get("requestId"))}))
        if row.get("type") == "user" and row.get("isMeta") is True:
            parent_index, parent = by_uuid.get(row.get("parentUuid"), (None, {}))
            parent_message = parent.get("message") or {}
            content = message.get("content")
            print(json.dumps({"session": Path(folder).name, "at": index, "kind": "meta message",
                              "content_is_text": isinstance(content, str), "content_chars": len(content) if isinstance(content, str) else None,
                              "parent_at": parent_index, "parent_type": parent.get("type"), "parent_is_meta": parent.get("isMeta"),
                              "parent_stop_reason": parent_message.get("stop_reason"),
                              "parent_output_tokens": (parent_message.get("usage") or {}).get("output_tokens"),
                              "parent_message_id_tail": str(parent_message.get("id"))[-6:] if parent_message.get("id") else None,
                              "parent_content_types": [part.get("type") for part in parent_message.get("content") or []] if isinstance(parent_message.get("content"), list) else None}))
