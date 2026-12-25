"""Sum the token use and run time of the first round's fault trials, by model and arm, from the tracked run registers.

Purpose: the owner decided (2026-12-05) to pursue a second fault round. Before any pilot, its cost has to be estimated,
         and the redesign's own cost claims (the L3 share) were guesses. This script measures what the first round used.
Inputs:  the run registers under provenance/ (tracked). It reads only arm, model, phase, status, times and usage; the
         registers hold no classification, and no trial record is read.
Outputs: a table on stdout; --output FILE saves it as JSON. Every attempt is counted, valid or not, since a failed
         attempt costs as much as a valid one; valid attempts are also counted separately. Each row also splits its
         attempts by status (VALID, REFUSAL, INVALID_OUTPUT, INVALID_TRACE) with tokens, minutes and, where Claude Code
         recorded it, list-price cost (model_usage costUSD); a model and arm with no valid attempt says "not measured"
         for the cost of a valid trial. Revised 2026-12-05 to split by status, as the second-round revision asked.
Serves:  the second-round design (proposal outside the repository). Date: 2026-12-05.
Usage:   uv run python scripts/adhoc/estimate_fault_round_tokens_20261205.py [--mga-root DIR] [--output FILE]
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path

REGISTERS = (
    "provenance/agentic_program_v2_2_1_run_register.jsonl",
    "provenance/agentic_program_claude_faults_opus_v1_run_register.jsonl",
    "provenance/agentic_program_claude_faults_fable_v1_run_register.jsonl",
)
FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def seconds(row: dict) -> float | None:
    """Wall time of one attempt, if both times are recorded."""
    try:
        return (datetime.fromisoformat(row["ended_at"]) - datetime.fromisoformat(row["started_at"])).total_seconds()
    except (KeyError, TypeError, ValueError):
        return None


def cost_usd(row: dict) -> float | None:
    """List-price cost Claude Code recorded for one attempt, summed over its models; None if none was recorded."""
    usage = row.get("model_usage") or {}
    costs = [entry["costUSD"] for entry in usage.values() if isinstance(entry, dict) and "costUSD" in entry]
    return sum(costs) if costs else None


def summarize(rows: list[dict]) -> dict:
    """Counts, mean tokens, minutes and recorded cost of a group of attempts."""
    usage = [row.get("usage") or {} for row in rows]
    times = [t for t in map(seconds, rows) if t is not None]
    costs = [c for c in map(cost_usd, rows) if c is not None]
    return {
        "attempts": len(rows),
        "attempts_without_usage": sum(not u for u in usage),
        "mean_per_attempt": {field: round(statistics.mean(u.get(field, 0) for u in usage if u)) for field in FIELDS if any(field in u for u in usage)},
        "total": {field: sum(u.get(field, 0) for u in usage) for field in FIELDS if any(field in u for u in usage)},
        "median_minutes": round(statistics.median(times) / 60, 1) if times else None,
        "sum_hours": round(sum(times) / 3600, 2) if times else None,
        "attempts_with_cost": len(costs),
        "cost_usd_list_total": round(sum(costs), 2) if costs else None,
        "cost_usd_list_mean": round(statistics.mean(costs), 3) if costs else None,
    }


def main() -> int:
    """Print and optionally save the table."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--mga-root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for name in REGISTERS:
        for line in (args.mga_root / name).read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("phase") == "fault":
                groups[(row["model"], row["arm"])].append(row)
    table = []
    for (model, arm), rows in sorted(groups.items()):
        valid = sum(row.get("status") == "VALID" for row in rows)
        entry = {"model": model, "arm": arm, "valid": valid, **summarize(rows)}
        statuses = sorted({str(row.get("status")) for row in rows})
        entry["by_status"] = {status: summarize([row for row in rows if str(row.get("status")) == status]) for status in statuses}
        total_cost = entry["cost_usd_list_total"]
        entry["cost_usd_list_per_valid_trial"] = (round(total_cost / valid, 2) if valid and total_cost is not None
                                                  else "not measured" if not valid else None)
        entry["valid_share"] = round(valid / len(rows), 3)
        table.append(entry)
        mean = entry["mean_per_attempt"]
        print(f"{model:18} {arm:3} attempts {entry['attempts']:3} valid {entry['valid']:3} no-usage {entry['attempts_without_usage']:2} "
              f"mean in {mean.get('input_tokens', 0):>8,} cache-write {mean.get('cache_creation_input_tokens', 0):>8,} "
              f"cache-read {mean.get('cache_read_input_tokens', 0):>9,} out {mean.get('output_tokens', 0):>6,} "
              f"median {entry['median_minutes']} min cost/attempt {entry['cost_usd_list_mean']} cost/valid {entry['cost_usd_list_per_valid_trial']}")
        for status, part in entry["by_status"].items():
            part_mean = part["mean_per_attempt"]
            print(f"    {status:15} {part['attempts']:3} mean in {part_mean.get('input_tokens', 0):>8,} "
                  f"cache-read {part_mean.get('cache_read_input_tokens', 0):>9,} out {part_mean.get('output_tokens', 0):>6,} "
                  f"median {part['median_minutes']} min cost/attempt {part['cost_usd_list_mean']}")
    if args.output:
        args.output.write_text(json.dumps(table, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
