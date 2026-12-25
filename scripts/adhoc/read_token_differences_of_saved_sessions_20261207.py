"""Read saved sessions with the route's own token-difference function and count the readings.

Purpose: the pilot runner now records, per trial, which sessions report other output tokens than their recorded
         replies hold (#1996). This runs the same function (gateway_runtime.output_token_difference) over saved
         session folders, to show what it makes of real transcripts. Counts only; no prompt, answer or evidence text.
Inputs:  one or more session folders (a specialist's folder counts as a session of its own). Read only; no model call.
Outputs: one JSON line per session with a difference or without a reading, then one line of totals.
Serves:  #1996. Date: 2026-12-07.
Usage:   uv run python scripts/adhoc/read_token_differences_of_saved_sessions_20261207.py SESSION_DIR [SESSION_DIR ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "prereg"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fault_round2"))

import gateway_runtime  # noqa: E402

totals = {"sessions": 0, "difference_0": 0, "difference_other": 0, "no_reading": 0}
for folder in sys.argv[1:]:
    work = Path(folder)
    found = gateway_runtime.output_token_difference(work)
    totals["sessions"] += 1
    if found is None:
        totals["no_reading"] += 1
        print(json.dumps({"session": work.name, "reading": None}))
    elif found["difference"]:
        totals["difference_other"] += 1
        print(json.dumps({"session": work.name, **found}))
    else:
        totals["difference_0"] += 1
print(json.dumps(totals))
