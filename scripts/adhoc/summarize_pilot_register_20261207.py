"""Count a pilot results folder's register by model, arm and status, with cost and what each session recorded.

Purpose: the tables of pilot results in provenance/fault_round2/README.md are read from the register of
         scripts/fault_round2/run_pilot.py, not typed. This prints, per model and arm, how many trials ended with
         each status and what they cost, and over the folder: accepted cuts, trials with a token difference, trials
         with refusal evidence, and the effort value Claude Code wrote on the assistant records of each model.
         Since #2009 a slot whose report was rejected has a second line: "statuses" counts lines, and
         "last_status_per_slot" counts each slot once, at its newest line. Since #2016 it also prints the cost
         per model, the lines with a token difference by status, and for each L3 line the shared evidence calls
         and the status of each specialist that ran.
         Counts only; no prompt, answer or evidence text. No model call.
Inputs:  one or more results folders (register.jsonl and sessions/).
Outputs: one JSON object per folder.
Serves:  issue #1962. Date: 2026-12-07.
Usage:   uv run python scripts/adhoc/summarize_pilot_register_20261207.py RESULTS_DIR [RESULTS_DIR ...]
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path


def summary(results: Path) -> dict[str, object]:
    """The counts of one results folder."""
    rows = [json.loads(line) for line in (results / "register.jsonl").read_text(encoding="utf-8").splitlines()]
    cells: dict[str, dict[str, object]] = {}
    effort: collections.Counter[str] = collections.Counter()
    last: dict[tuple[object, ...], dict[str, object]] = {}
    for row in rows:
        last[(row["model"], row.get("case"), row["arm"], row.get("replicate"))] = row
        cell = cells.setdefault(f"{row['model']} {row['arm']}", {"statuses": collections.Counter(), "cost_usd": 0.0})
        cell["statuses"][row["status"]] += 1  # type: ignore[index]
        cell["cost_usd"] = round(float(cell["cost_usd"]) + (row.get("cost_usd_reported") or 0.0), 4)  # type: ignore[arg-type]
        native = results / str(row.get("work_path")) / "native.jsonl"
        if row.get("work_path") and native.is_file():
            for line in native.read_text(encoding="utf-8").splitlines():
                record = json.loads(line)
                if record.get("type") == "assistant" and record.get("message", {}).get("model") == row["model"]:
                    effort[f"{row['model']}: {record.get('effort')}"] += 1
    return {
        "folder": results.name,
        "lines": len(rows),
        "route_ids": sorted({str(row.get("route_id")) for row in rows}),
        "cells": {name: {"statuses": dict(cell["statuses"]), "cost_usd": cell["cost_usd"],  # type: ignore[call-overload]
                         "last_status_per_slot": dict(collections.Counter(
                             str(row["status"]) for row in last.values() if f"{row['model']} {row['arm']}" == name))}
                  for name, cell in sorted(cells.items())},
        "lines_of_a_second_attempt": sum(int(row.get("attempt") or 1) > 1 for row in rows),
        "cost_usd": round(sum(row.get("cost_usd_reported") or 0.0 for row in rows), 4),
        "cost_usd_by_model": {model: round(sum(row.get("cost_usd_reported") or 0.0
                                               for row in rows if row["model"] == model), 4)
                              for model in sorted({str(row["model"]) for row in rows})},
        "lines_with_token_difference_by_status": dict(sorted(collections.Counter(
            str(row["status"]) for row in rows if row.get("sessions_with_output_token_difference")).items())),
        "l3_lines": [{"model": row["model"], "status": row["status"],
                      "shared_evidence_calls": row.get("shared_evidence_calls"),
                      "specialists": row.get("child_statuses")} for row in rows if row["arm"] == "L3"],
        "accepted_cuts": sum(row.get("output_cuts_accepted_in_trial") or 0 for row in rows),
        "trials_with_token_difference": sum(bool(row.get("sessions_with_output_token_difference")) for row in rows),
        "trials_with_refusal_evidence": sum(bool(row.get("refusal_evidence")) for row in rows),
        "effort_on_top_level_assistant_records": dict(sorted(effort.items())),
    }


for folder in sys.argv[1:]:
    print(json.dumps(summary(Path(folder))))
