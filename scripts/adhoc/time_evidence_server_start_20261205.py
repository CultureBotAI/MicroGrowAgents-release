"""Time how long the registered and the gateway-route evidence servers take to answer their first request.

Purpose: the session audit rejects a session whose evidence server is not connected when Claude Code starts, and
         the stand-in used by the tests cannot show a slow start. This starts each server on the registered evidence
         folder as an L2 session would, sends initialize and tools/list, and reports the seconds to the first answer
         and the tool count. Calls no model.
Inputs:  none (the registered evidence folder). --repeats N (default 5).
Outputs: JSON on stdout: per server the seconds of each start, their median and the number of tools listed.
Serves:  issue #1962. Date: 2026-12-05.
Usage:   uv run python scripts/adhoc/time_evidence_server_start_20261205.py
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERVERS = {
    "registered": ROOT / "scripts/prereg/claude_evidence_server.py",
    "gateway": ROOT / "scripts/fault_round2/gateway_evidence_server.py",
}


def start_once(server: Path, work: Path) -> tuple[float, int]:
    """Seconds from launch to the initialize answer, and the number of tools then listed."""
    config = {
        "work": str(work), "bundle": str(ROOT / "provenance/prereg/evidence_v1"), "arm": "L2", "max_calls": 24,
        "budget_path": str(work / "evidence_call_budget.txt"), "historical": False, "allow_drift": False,
    }
    (work / "runtime.json").write_text(json.dumps(config))
    began = time.perf_counter()
    process = subprocess.Popen([sys.executable, str(server), "--config", str(work / "runtime.json")],  # noqa: S603
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    assert process.stdin and process.stdout
    process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}) + "\n")
    process.stdin.flush()
    json.loads(process.stdout.readline())
    seconds = time.perf_counter() - began
    process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}) + "\n")
    process.stdin.flush()
    tools = len(json.loads(process.stdout.readline())["result"]["tools"])
    process.stdin.close()
    process.wait(timeout=30)
    return seconds, tools


def main() -> int:
    """Time each server and print the result."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    found = {}
    for name, server in SERVERS.items():
        runs = []
        for _ in range(args.repeats):
            with tempfile.TemporaryDirectory() as folder:
                runs.append(start_once(server, Path(folder)))
        found[name] = {"seconds": [round(s, 3) for s, _ in runs], "median_seconds": round(statistics.median(s for s, _ in runs), 3),
                       "tools": sorted({t for _, t in runs})}
    print(json.dumps(found, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
