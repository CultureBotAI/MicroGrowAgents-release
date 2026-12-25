"""Count the replies and the cut replies in saved sessions of the pilot route, by model.

Purpose: before a canary of the route's request header (#1963), say how often a reply was stopped by max_tokens
         without it, so that "no cut in n replies" can be read against what was expected. Counts only: no prompt,
         answer or evidence text.
Inputs:  one or more session folders holding native.jsonl and runtime.json (a specialist's folder counts as a
         session of its own). Read only; no model call.
Outputs: one JSON line per session, then one per model: sessions, sessions with a cut, replies, cut replies.
         A request that left no record (see compare_recorded_and_reported_output_tokens_20261207.py) is not seen.
Serves:  #1963. Date: 2026-12-07.
Usage:   uv run python scripts/adhoc/count_cut_replies_in_saved_sessions_20261207.py SESSION_DIR [SESSION_DIR ...]
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

totals: dict[str, dict[str, int]] = defaultdict(lambda: {"sessions": 0, "sessions_with_cut": 0, "replies": 0, "cut": 0})
for folder in sys.argv[1:]:
    work = Path(folder)
    model = json.loads((work / "runtime.json").read_text())["model"]
    replies: set[str] = set()
    cut: set[str] = set()
    for line in (work / "native.jsonl").read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        message = row.get("message") or {}
        if row.get("type") != "assistant" or not message.get("id"):
            continue
        replies.add(message["id"])
        if message.get("stop_reason") == "max_tokens":
            cut.add(message["id"])
    print(json.dumps({"session": work.name, "model": model, "replies": len(replies), "cut": len(cut)}))
    total = totals[model]
    total["sessions"] += 1
    total["sessions_with_cut"] += bool(cut)
    total["replies"] += len(replies)
    total["cut"] += len(cut)
for model in sorted(totals):
    print(json.dumps({"model": model, **totals[model]}))
